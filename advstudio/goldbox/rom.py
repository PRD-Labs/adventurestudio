"""
Low-level EasyFlash cartridge handling for the C64 Gold Box EasyFlash conversions.

Layers
------
* CRT container   : 'C64 CARTRIDGE' header + CHIP packets (hardware type 32 = EasyFlash)
* Linear flash    : 64 banks x 16 KiB (ROML $8000 + ROMH $A000), addressed bank*0x4000+offset
* Directory       : bank 0 ROMH ($A000), 24-byte entries:
                      name[16] type[1] bank[1] pad[1] offset[2 LE] size[3 LE]
                    type $01 = packed data file, $81 = fixed flash slot (save games)
* XX containers   : files named ...XX hold numbered sub-files; they start with a table
                    of N x 3 bytes (bank, offset LE) pointing at each sub-file.  Missing
                    numbers point at the previous existing sub-file.
* RLE             : every data file = header[2] esc[1] then literals / (esc,count,value);
                    (esc,0) terminates.
"""
import struct

BANK_SIZE = 0x4000
NUM_BANKS = 64
FLASH_SIZE = BANK_SIZE * NUM_BANKS
DIR_ENTRY = 24
DIR_AREA = 0x1800          # $A000-$B7FF; EAPI lives at $B800 in bank 0 ROMH


# ----------------------------------------------------------------------------- RLE
def rle_decode(data):
    """Return (decoded_bytes, header2, esc, consumed)."""
    if len(data) < 3:
        raise ValueError("too short for RLE")
    esc = data[2]
    out = bytearray()
    i = 3
    n = len(data)
    while i < n:
        c = data[i]
        if c == esc:
            cnt = data[i + 1]
            if cnt == 0:
                return bytes(out), bytes(data[:2]), esc, i + 2
            out += bytes([data[i + 2]]) * cnt
            i += 3
        else:
            out.append(c)
            i += 1
    raise ValueError("RLE stream has no terminator")


def rle_encode(raw, header=b"\x40\x00", esc=None):
    raw = bytes(raw)
    if esc is None:
        counts = [0] * 256
        for b in raw:
            counts[b] += 1
        esc = min(range(1, 256), key=lambda v: (counts[v], v))
    out = bytearray(header[:2])
    out.append(esc)
    i, n = 0, len(raw)
    while i < n:
        v = raw[i]
        j = i + 1
        while j < n and raw[j] == v and j - i < 255:
            j += 1
        run = j - i
        if run >= 4 or v == esc:
            out += bytes([esc, run, v])
        else:
            out += bytes([v]) * run
        i = j
    out += bytes([esc, 0])
    return bytes(out)


def is_rle(data):
    try:
        _, _, _, used = rle_decode(data)
        return used == len(data)
    except (ValueError, IndexError):
        return False


# ----------------------------------------------------------------------------- CRT
class Cartridge:
    """An EasyFlash image held as a flat 1 MiB flash array."""

    def __init__(self):
        self.flash = bytearray(b"\xff" * FLASH_SIZE)
        self.present = set()            # (bank, 0 | 1) halves present in the CRT
        self.name = b"EasyFlash"
        self.exrom, self.game = 1, 0

    @classmethod
    def load(cls, path_or_bytes):
        d = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, "rb").read()
        if d[:16] != b"C64 CARTRIDGE   ":
            raise ValueError("not a .crt file")
        hlen = struct.unpack(">I", d[0x10:0x14])[0]
        hw = struct.unpack(">H", d[0x16:0x18])[0]
        if hw != 32:
            raise ValueError("cartridge hardware type %d is not EasyFlash (32)" % hw)
        c = cls()
        c.exrom, c.game = d[0x18], d[0x19]
        c.name = d[0x20:0x40].rstrip(b"\0")
        p = hlen
        while p + 16 <= len(d):
            if d[p:p + 4] != b"CHIP":
                raise ValueError("bad CHIP packet at %#x" % p)
            plen, ctype, bank, addr, size = struct.unpack(">IHHHH", d[p + 4:p + 16])
            body = d[p + 16:p + 16 + size]
            half = 0 if addr == 0x8000 else 1
            if size == 0x4000 and addr == 0x8000:   # 16K packet
                c.flash[bank * BANK_SIZE: bank * BANK_SIZE + 0x4000] = body
                c.present |= {(bank, 0), (bank, 1)}
            else:
                o = bank * BANK_SIZE + half * 0x2000
                c.flash[o:o + size] = body
                c.present.add((bank, half))
            p += plen
        return c

    def to_bytes(self):
        hdr = bytearray(b"C64 CARTRIDGE   ")
        hdr += struct.pack(">IHHBB", 0x40, 0x0100, 32, self.exrom, self.game)
        hdr += b"\0" * 6
        hdr += self.name[:32].ljust(32, b"\0")
        out = bytearray(hdr)
        for bank, half in sorted(self.present):
            o = bank * BANK_SIZE + half * 0x2000
            out += b"CHIP" + struct.pack(">IHHHH", 0x2010, 2, bank, 0x8000 + half * 0x2000, 0x2000)
            out += self.flash[o:o + 0x2000]
        return bytes(out)

    def save(self, path):
        with open(path, "wb") as f:
            f.write(self.to_bytes())

    def mark_used(self, start, end):
        """Mark every 8K half touched by [start,end) as present."""
        for a in range(start - start % 0x2000, end, 0x2000):
            self.present.add((a // BANK_SIZE, (a % BANK_SIZE) // 0x2000))


# ----------------------------------------------------------------------------- Directory
class DirEntry:
    __slots__ = ("name", "type", "bank", "pad", "offset", "size")

    def __init__(self, name, type_, bank, pad, offset, size):
        self.name, self.type, self.bank, self.pad, self.offset, self.size = name, type_, bank, pad, offset, size

    @property
    def linear(self):
        return self.bank * BANK_SIZE + self.offset

    def pack(self):
        n = self.name.encode("latin1")[:16].ljust(16, b"\0")
        return n + bytes([self.type, self.bank, self.pad, self.offset & 0xff, self.offset >> 8,
                          self.size & 0xff, (self.size >> 8) & 0xff, self.size >> 16])

    def to_json(self):
        return {"name": self.name, "type": self.type, "bank": self.bank, "pad": self.pad,
                "offset": self.offset, "size": self.size}

    @classmethod
    def from_json(cls, j):
        return cls(j["name"], j["type"], j["bank"], j.get("pad", 0), j["offset"], j["size"])


def read_directory(cart):
    base = 0 * BANK_SIZE + 0x2000      # bank 0 ROMH
    ents = []
    for i in range(DIR_AREA // DIR_ENTRY):
        e = cart.flash[base + i * DIR_ENTRY: base + (i + 1) * DIR_ENTRY]
        if e == b"\xff" * DIR_ENTRY:
            break
        name = e[:16].split(b"\0")[0].decode("latin1")
        ents.append(DirEntry(name, e[16], e[17], e[18], e[19] | e[20] << 8, e[21] | e[22] << 8 | e[23] << 16))
    return ents


def write_directory(cart, entries, clear_to=None):
    base = 0x2000
    blob = b"".join(e.pack() for e in entries)
    if len(blob) > DIR_AREA:
        raise ValueError("too many directory entries")
    end = max(len(blob), clear_to or 0)
    cart.flash[base:base + end] = blob + b"\xff" * (end - len(blob))


# ----------------------------------------------------------------------------- XX containers
def split_container(blob, start_linear):
    """Split an XX container.  Returns (index_map, chunks) where index_map[i] is the
    chunk number used by sub-file i, and chunks is the list of unique sub-file bytes."""
    first = blob[0] * BANK_SIZE + (blob[1] | blob[2] << 8)
    count = (first - start_linear) // 3
    ptrs = [blob[i * 3] * BANK_SIZE + (blob[i * 3 + 1] | blob[i * 3 + 2] << 8) for i in range(count)]
    uniq = sorted(set(ptrs))
    end = start_linear + len(blob)
    chunks = []
    for k, u in enumerate(uniq):
        e = uniq[k + 1] if k + 1 < len(uniq) else end
        chunks.append(bytes(blob[u - start_linear: e - start_linear]))
    pos = {u: k for k, u in enumerate(uniq)}
    return [pos[p] for p in ptrs], chunks


def join_container(index_map, chunks, start_linear):
    count = len(index_map)
    addr = start_linear + count * 3
    starts = []
    for c in chunks:
        starts.append(addr)
        addr += len(c)
    table = bytearray()
    for k in index_map:
        a = starts[k]
        table += bytes([a // BANK_SIZE, (a % BANK_SIZE) & 0xff, (a % BANK_SIZE) >> 8])
    return bytes(table) + b"".join(chunks)
