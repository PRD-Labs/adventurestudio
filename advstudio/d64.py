"""
Write (and read back) a 1541 disk image (.d64): 35 tracks, 683 sectors, 664 blocks free - and a
1571's (.d71): both sides, 70 tracks, 1328 blocks free (track 18 the directory, track 53 the
second side's BAM).
Files are laid out as a 1541 lays them out itself - from track 17 outwards, each file's
sectors 10 apart on a track (the interleave that lets a 1541 read the next sector without
waiting a whole turn of the disk) - so a real drive loads them at its usual speed.
"""

DIRT = 18
BAM2 = 53                       # a 1571's second side: its BAM in sector 0, the rest of the track kept
CAPACITY = 664                  # blocks free on an empty disk
CAPACITY71 = 1328
DIR_ENTRIES = 144               # 18 directory sectors x 8
INTERLEAVE = 10
DIR_INTERLEAVE = 3


def spt(t):
    if t > 35:
        t -= 35
    return 21 if t <= 17 else 19 if t <= 24 else 18 if t <= 30 else 17


def _off(t, s):
    return (sum(spt(k) for k in range(1, t)) + s) * 256


def _pet(name, n=16):
    b = name.upper().encode("ascii", "replace")[:n]
    return b + b"\xa0" * (n - len(b))


def blocks(data):
    return max(1, (len(data) + 253) // 254)


def make_d71(path, files, disk_name="ADVENTURE", disk_id="AS"):
    """A 1571 disk: the first files on the first side (BOOT among them: a 1571 starts in 1541
    mode, which reads only that side, until it's told otherwise)."""
    return make_d64(path, files, disk_name, disk_id, sides=2)


def make_d64(path, files, disk_name="ADVENTURE", disk_id="AS", sides=1):
    """files: [(name, bytes)] in directory order.  Raises ValueError if they don't fit."""
    ntr = 35 * sides
    cap = CAPACITY * sides
    what = "a 1541" if sides == 1 else "a 1571"
    img = bytearray(_off(ntr + 1, 0))
    used = {(DIRT, 0)}
    if sides == 2:
        used |= {(BAM2, s) for s in range(spt(BAM2))}
    if len(files) > DIR_ENTRIES:
        raise ValueError("%d files: %s disk's directory holds %d" % (len(files), what, DIR_ENTRIES))
    if sum(blocks(d) for _, d in files) > cap:
        raise ValueError("%d blocks: %s disk holds %d" % (sum(blocks(d) for _, d in files), what, cap))
    order = []                                  # the tracks in the order a 1541 uses them
    for k in range(1, 18):
        order += [DIRT - k, DIRT + k] if DIRT + k <= 35 else [DIRT - k]
    tracks = [t for t in order if 1 <= t <= 35]
    if sides == 2:                              # then the second side, outwards from its middle
        tracks += [t + 35 for t in tracks if t + 35 != BAM2]

    def alloc(prev=None):
        if prev is not None:                    # the same track, INTERLEAVE on, if there's room
            t, s = prev
            n = spt(t)
            for k in range(n):
                c = (s + INTERLEAVE + k) % n
                if (t, c) not in used:
                    used.add((t, c))
                    return t, c
        for t in tracks:
            for s in range(spt(t)):
                if (t, s) not in used:
                    used.add((t, s))
                    return t, s
        raise ValueError("disk full")

    entries = []
    for name, data in files:
        chunks = [data[i:i + 254] for i in range(0, len(data), 254)] or [b""]
        secs = []
        for _ in chunks:
            secs.append(alloc(secs[-1] if secs else None))
        for k, (t, s) in enumerate(secs):
            o = _off(t, s)
            if k + 1 < len(secs):
                img[o], img[o + 1] = secs[k + 1]
            else:
                img[o], img[o + 1] = 0, len(chunks[k]) + 1
            img[o + 2:o + 2 + len(chunks[k])] = chunks[k]
        entries.append((name, secs[0], len(secs)))
    # the directory: track 18 from sector 1, 3 apart
    dsecs = []
    s = 1
    for i in range(0, max(1, len(entries)), 8):
        while (DIRT, s) in used:
            s = (s + 1) % spt(DIRT)
        used.add((DIRT, s))
        dsecs.append((DIRT, s))
        s = (s + DIR_INTERLEAVE) % spt(DIRT)
    for k, (t, s) in enumerate(dsecs):
        o = _off(t, s)
        if k + 1 < len(dsecs):
            img[o], img[o + 1] = dsecs[k + 1]
        else:
            img[o], img[o + 1] = 0, 0xFF
        for j, (name, (ft, fs), nb) in enumerate(entries[k * 8:k * 8 + 8]):
            e = o + j * 32
            img[e + 2] = 0x82                   # a closed PRG
            img[e + 3], img[e + 4] = ft, fs
            img[e + 5:e + 21] = _pet(name)
            img[e + 30], img[e + 31] = nb & 0xFF, nb >> 8
    # the BAM: track 18 sector 0 (and 53/0 for the second side's bits, its counts at 18/0 $dd-)
    o = _off(DIRT, 0)
    img[o:o + 4] = bytes([DIRT, 1, 0x41, 0x80 if sides == 2 else 0])
    for t in range(1, ntr + 1):
        free = [s for s in range(spt(t)) if (t, s) not in used]
        bits = 0
        for s in free:
            bits |= 1 << s
        if t <= 35:
            b = o + 4 * t
            img[b] = len(free)
            img[b + 1], img[b + 2], img[b + 3] = bits & 0xFF, (bits >> 8) & 0xFF, bits >> 16
        else:
            img[o + 0xDD + t - 36] = len(free)
            b = _off(BAM2, 0) + 3 * (t - 36)
            img[b], img[b + 1], img[b + 2] = bits & 0xFF, (bits >> 8) & 0xFF, bits >> 16
    img[o + 0x90:o + 0xA0] = _pet(disk_name)
    img[o + 0xA0:o + 0xA2] = b"\xa0\xa0"
    img[o + 0xA2:o + 0xA4] = disk_id.upper().encode("ascii")[:2].ljust(2, b"0")
    img[o + 0xA4] = 0xA0
    img[o + 0xA5:o + 0xA7] = b"2A"
    img[o + 0xA7:o + 0xAB] = b"\xa0" * 4
    open(path, "wb").write(img)
    return free_blocks(img)


def free_blocks(img):
    o = _off(DIRT, 0)
    n = sum(img[o + 4 * t] for t in range(1, 36) if t != DIRT)
    if len(img) > _off(36, 0):
        n += sum(img[o + 0xDD + k] for k in range(35))
    return n


def read_d64(path):
    """-> (disk name, {file name: bytes}) - the files as the 1541 would load them."""
    img = open(path, "rb").read()
    o = _off(DIRT, 0)
    name = img[o + 0x90:o + 0xA0].rstrip(b"\xa0").decode("latin1")
    out = {}
    t, s = img[o], img[o + 1]
    seen = set()
    while t and (t, s) not in seen:
        seen.add((t, s))
        d = _off(t, s)
        for j in range(8):
            e = d + j * 32
            if img[e + 2] & 7 == 2:
                fn = img[e + 5:e + 21].rstrip(b"\xa0").decode("latin1")
                ft, fs = img[e + 3], img[e + 4]
                data = bytearray()
                chain = set()
                while ft and (ft, fs) not in chain:
                    chain.add((ft, fs))
                    p = _off(ft, fs)
                    nt, ns = img[p], img[p + 1]
                    data += img[p + 2:p + 256] if nt else img[p + 2:p + ns + 1]
                    ft, fs = nt, ns
                out[fn] = bytes(data)
        t, s = img[d], img[d + 1]
    return name, out
