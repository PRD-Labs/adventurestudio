"""
ARC 2.50 archives (the C64 ARC by Chris Smeets / Ampere Metal, v4.6 with subdirectories):
the package for a CMD HD.  On the C64:  ARC/X NAME  unpacks it into a subdirectory of the
current partition (ARC 2.50 v4 rebuilds directories from its D entries).

The format, as written by ARC's write_entry_header and read by arc_read_archive:
an archive is a series of entries, each starting on a 254-byte block (a disk sector's data)
and padded with zeros to the end of its last block:

    +0     version 2
    +1     method: 0 stored, 1 packed (RLE)        (2-5: Huffman / LZW, not written here)
    +2,3   checksum: the sum (16 bits) of each original byte EOR a counter 1, 2, 3 ...
    +4..6  original length (24 bits)
    +7,8   the entry's length in 254-byte blocks
    +9     file type letter: P S U R, or D (a directory: enter it; the name "<-" leaves it)
    +10    name length, then the name (PETSCII, up to 16)
           then the REL record length ($FE for other files) and the date (MS-DOS style)
    packed only: the RLE escape byte ($FE); runs are ESC count byte (count 0 = 256)
    then the data.

The archive ends where the file ends.
"""
import datetime

BLOCK = 254
ESC = 0xFE


def checksum(data):
    s, c = 0, 0
    for b in data:
        c = (c + 1) & 0xFF
        s = (s + (b ^ c)) & 0xFFFF
    return s


def rle(data):
    """ARC's packing (rle_compress): runs of 3 or more, and any run of the escape byte, become
    ESC count byte (count up to 255); everything else is copied."""
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        b = data[i]
        j = i + 1
        while j < n and data[j] == b and j - i < 255:
            j += 1
        run = j - i
        if run >= 3 or b == ESC:
            out += bytes([ESC, run, b])
        else:
            out += bytes([b]) * run
        i = j
    return bytes(out)


def unrle(data, version=2):
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == ESC:
            cnt, val = data[i + 1], data[i + 2]
            if cnt == 0:
                cnt = 255 if version == 1 else 256
            out += bytes([val]) * cnt
            i += 3
        else:
            out.append(b)
            i += 1
    return bytes(out)


def dos_date(d=None):
    d = d or datetime.date.today()
    return ((max(1980, d.year) - 1980) << 9) | (d.month << 5) | d.day


def petscii_name(name, length=16):
    """A CBM file name: upper case, no characters the DOS treats specially."""
    s = "".join(ch for ch in name.upper() if ch.isalnum() or ch in " .-+!#$%&'()/<>[]")
    return (s.strip() or "FILE")[:length]


def entry(name, data, ftype="P", date=None, pack=True):
    """One entry, padded to whole 254-byte blocks."""
    nm = name.encode("latin-1")[:16]
    method, body = 0, bytes(data)
    if pack and ftype != "D":
        p = rle(data)
        if len(p) + 1 < len(data):
            method, body = 1, bytes([ESC]) + p
    dt = dos_date(date)
    head = bytearray([2, method])
    cs = checksum(data) if ftype != "D" else 0
    head += bytes([cs & 0xFF, cs >> 8])
    head += bytes([len(data) & 0xFF, (len(data) >> 8) & 0xFF, (len(data) >> 16) & 0xFF])
    head += b"\0\0"                                   # blocks: below
    head += bytes([ord(ftype), len(nm)]) + nm
    head += bytes([0xFE, dt & 0xFF, dt >> 8])
    total = len(head) + len(body)
    blocks = max(1, -(-total // BLOCK))
    head[7], head[8] = blocks & 0xFF, blocks >> 8
    out = bytes(head) + body
    return out + b"\0" * (blocks * BLOCK - len(out))


def make_archive(files, folder=None, date=None):
    """files: [(name, bytes)] (PRG files, with their load address, as on the disk).  folder: the
    subdirectory ARC/X makes and unpacks into (None: the current directory)."""
    out = bytearray()
    if folder:
        out += entry(petscii_name(folder), b"", "D", date)
    for name, data in files:
        out += entry(petscii_name(name), data, "P", date)
    if folder:
        out += entry("\x5f", b"", "D", date)          # "<-": back out of it
    return bytes(out)


def read_archive(data):
    """[(type, name, bytes)] - the way ARC/X reads it (used to check what we write)."""
    out = []
    p = 0
    while p + BLOCK <= len(data):
        blk = data[p:p + BLOCK]
        if blk.count(blk[0]) == BLOCK:                # padding: the archive has ended
            break
        ver, method = blk[0], blk[1]
        if ver not in (1, 2):
            raise ValueError("bad entry version %d at %d" % (ver, p))
        cs = blk[2] | blk[3] << 8
        size = blk[4] | blk[5] << 8 | blk[6] << 16
        blocks = blk[7] | blk[8] << 8
        ftype = chr(blk[9])
        nl = blk[10]
        name = bytes(blk[11:11 + nl]).decode("latin-1")
        q = p + 11 + nl + (3 if ver == 2 else 0)
        end = p + blocks * BLOCK
        if method == 0:
            body = data[q:q + size]
        elif method == 1:
            esc = data[q]
            if esc != ESC:
                raise ValueError("unexpected escape byte")
            raw = unrle(data[q + 1:end], ver)
            body = raw[:size]
        else:
            raise ValueError("method %d not read here" % method)
        if ftype != "D" and checksum(body) != cs:
            raise ValueError("checksum error in %s" % name)
        if len(body) != size:
            raise ValueError("length error in %s" % name)
        out.append((ftype, name, bytes(body)))
        p = end
    return out
