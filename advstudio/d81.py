"""
Write a 1581 disk image (.d81): 80 tracks x 40 sectors x 256 bytes.  VICE runs it on an emulated
1581 (or CMD HD with a 1581 partition); the files can be copied to a CMD HD native partition.
"""

TRACKS, SECTORS = 80, 40
DIRT = 40
CAPACITY = 3160                 # blocks free on an empty disk (track 40 is the directory's)
DIR_ENTRIES = 296               # 37 directory sectors (40/3-39) x 8


def _pet(name, n=16):
    b = name.upper().encode("ascii", "replace")[:n]
    return b + b"\xa0" * (n - len(b))


def make_d81(path, files, disk_name="ADVENTURE", disk_id="AS"):
    """files: [(name, bytes)] in directory order -> blocks free.  ValueError if they don't fit."""
    total = sum(max(1, (len(d) + 253) // 254) for _, d in files)
    if total > CAPACITY:
        raise ValueError("%d blocks: a 1581 disk holds %d" % (total, CAPACITY))
    if len(files) > DIR_ENTRIES:
        raise ValueError("%d files: a 1581 disk's directory holds %d" % (len(files), DIR_ENTRIES))
    img = bytearray(TRACKS * SECTORS * 256)
    used = {(DIRT, 0), (DIRT, 1), (DIRT, 2)}

    def off(t, s):
        return ((t - 1) * SECTORS + s) * 256

    def alloc():
        for t in list(range(DIRT - 1, 0, -1)) + list(range(DIRT + 1, TRACKS + 1)):
            for s in range(SECTORS):
                if (t, s) not in used:
                    used.add((t, s))
                    return t, s
        raise ValueError("disk full")

    entries = []
    for name, data in files:
        blocks = []
        chunks = [data[i:i + 254] for i in range(0, len(data), 254)] or [b""]
        for _ in chunks:
            blocks.append(alloc())
        for k, (t, s) in enumerate(blocks):
            o = off(t, s)
            chunk = chunks[k]
            if k + 1 < len(blocks):
                img[o], img[o + 1] = blocks[k + 1]
            else:
                img[o], img[o + 1] = 0, len(chunk) + 1
            img[o + 2:o + 2 + len(chunk)] = chunk
        entries.append((name, blocks[0], len(blocks)))
    # directory: track 40 from sector 3
    dsecs = []
    for i in range(0, max(1, len(entries)), 8):
        t, s = DIRT, 3 + len(dsecs)
        used.add((t, s))
        dsecs.append((t, s))
    for k, (t, s) in enumerate(dsecs):
        o = off(t, s)
        if k + 1 < len(dsecs):
            img[o], img[o + 1] = dsecs[k + 1]
        else:
            img[o], img[o + 1] = 0, 0xFF
        for j, (name, (ft, fs), nb) in enumerate(entries[k * 8:k * 8 + 8]):
            e = o + j * 32
            img[e + 2] = 0x82                      # closed PRG
            img[e + 3], img[e + 4] = ft, fs
            img[e + 5:e + 21] = _pet(name)
            img[e + 30], img[e + 31] = nb & 0xFF, nb >> 8
    # header
    o = off(DIRT, 0)
    img[o:o + 4] = bytes([DIRT, 3, 0x44, 0])
    img[o + 4:o + 20] = _pet(disk_name)
    img[o + 20:o + 22] = b"\xa0\xa0"
    img[o + 22:o + 24] = disk_id.encode()[:2].ljust(2)
    img[o + 24] = 0xA0
    img[o + 25:o + 27] = b"3D"
    img[o + 27:o + 29] = b"\xa0\xa0"
    # BAM: 40/1 (tracks 1-40), 40/2 (41-80)
    for half, (bs, t0) in enumerate(((1, 1), (2, 41))):
        o = off(DIRT, bs)
        img[o:o + 8] = bytes([DIRT if half == 0 else 0, 2 if half == 0 else 0xFF, 0x44, 0xBB]) + disk_id.encode()[:2].ljust(2) + bytes([0xC0, 0])
        for k in range(40):
            t = t0 + k
            free = [s for s in range(SECTORS) if (t, s) not in used]
            e = o + 0x10 + k * 6
            img[e] = len(free)
            bits = 0
            for s in free:
                bits |= 1 << s
            img[e + 1:e + 6] = bits.to_bytes(5, "little")
    open(path, "wb").write(img)
    return CAPACITY - total


def read_d81(path):
    """[(name, data)] of the PRG files in a .d81 (for tests)."""
    img = open(path, "rb").read()
    off = lambda t, s: ((t - 1) * SECTORS + s) * 256
    out = []
    t, s = DIRT, 3
    while t:
        o = off(t, s)
        for j in range(8):
            e = o + j * 32
            if img[e + 2] & 7 == 2:
                name = img[e + 5:e + 21].rstrip(b"\xa0").decode("ascii")
                ft, fs = img[e + 3], img[e + 4]
                data = bytearray()
                while ft:
                    so = off(ft, fs)
                    nt, ns = img[so], img[so + 1]
                    data += img[so + 2:so + 256] if nt else img[so + 2:so + ns + 1]
                    ft, fs = nt, ns
                out.append((name, bytes(data)))
        t, s = img[o], img[o + 1]
    return out
