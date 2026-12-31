"""
Datasette images (.TAP, version 1): pulses, each the time from one falling edge of the tape's
signal to the next (a byte = that many 8-cycle units; 0 = a long one, its cycles in 3 bytes).

Two kinds of recording go on a game tape:

* The KERNAL's own (for BOOT, the first file: LOAD finds it with no help).  Each byte is a
  "new byte" mark (long, medium), 8 bits (low bit first: 0 = short, medium; 1 = medium, short)
  and an odd parity bit; a block is a leader of short pulses, a countdown ($89..$81), the bytes,
  their XOR and an end mark (long, short), then the same again ($09..$01) after a short gap.  A
  file is a header block (type, start, end, name: 192 bytes) and a data block.

* The studio's turbo recording (every other file): a bit is one pulse, 0 short and 1 long, a
  byte 8 bits high bit first.  A block starts after a run of 0 bits with the sync bytes $A5 $5A
  and a kind:  'H' a file's header packet - its name (16, padded with 0s), load address, length
  and their XOR;  'D' its data packet - the bytes and their XOR;  'E' the end of the tape.  The loader (engine/boottape.s) finds a file by name
  from wherever the tape is: every file has a name of its own, so from the start of the tape
  it is always found.
"""

CPU_HZ = 985248                         # a PAL C64

# the KERNAL's pulses (8-cycle units)
ROM_S, ROM_M, ROM_L = 0x30, 0x42, 0x56
# the turbo's: a 0 bit, a 1 bit; the loader's dividing line is between them (in cycles)
TURBO_0, TURBO_1 = 0x20, 0x38
TURBO_SPLIT = (TURBO_0 + TURBO_1) * 4   # 352 cycles
SYNC = (0xA5, 0x5A)


class Tape:
    """A tape being recorded: pulses in 8-cycle units (ints) and silences (('gap', cycles))."""

    def __init__(self):
        self.p = []

    # ---------------------------------------------------------------- the KERNAL's recording
    def _rom_byte(self, b):
        p = self.p
        p += [ROM_L, ROM_M]
        par = 1
        for i in range(8):
            bit = (b >> i) & 1
            par ^= bit
            p += [ROM_M, ROM_S] if bit else [ROM_S, ROM_M]
        p += [ROM_M, ROM_S] if par else [ROM_S, ROM_M]

    def _rom_block(self, data, leader):
        self.p += [ROM_S] * leader
        for copy, first in ((0, 0x89), (1, 0x09)):
            if copy:
                self.p += [ROM_S] * 0x4F
            for k in range(9):
                self._rom_byte(first - k)
            x = 0
            for b in data:
                self._rom_byte(b)
                x ^= b
            self._rom_byte(x)
            self.p += [ROM_L, ROM_S]            # the end of the data
        self.p += [ROM_S] * 0x4E

    def rom_eot(self):
        """The KERNAL's end-of-tape block (header type 5): a search for a name stops at it."""
        self._rom_block(bytes([5]).ljust(192, b" "), 0x6A00)

    def rom_file(self, name, prg):
        """A program as LOAD reads it (type 1: BASIC, loads where the header says with ,1)."""
        start = prg[0] | prg[1] << 8
        body = prg[2:]
        end = start + len(body)
        hdr = bytes([1, start & 255, start >> 8, end & 255, end >> 8])
        hdr += name.upper().encode("ascii")[:16].ljust(16, b" ")
        hdr = hdr.ljust(192, b" ")
        self._rom_block(hdr, 0x6A00)
        self._rom_block(body, 0x1A00)

    # ---------------------------------------------------------------- the studio's turbo
    def _bits(self, b):
        for i in range(7, -1, -1):
            self.p.append(TURBO_1 if (b >> i) & 1 else TURBO_0)

    def _pilot(self, n):
        self.p += [TURBO_0] * n

    def _block(self, kind, data, pilot):
        self._pilot(pilot)
        for b in SYNC + (kind,):
            self._bits(b)
        for b in data:
            self._bits(b)

    def turbo_file(self, name, prg):
        """A file the turbo loader finds by its name: its header packet, then its data packet."""
        addr = prg[0] | prg[1] << 8
        body = prg[2:]
        nm = name.upper().encode("ascii")[:16].ljust(16, b"\0")
        h = nm + bytes([addr & 255, addr >> 8, len(body) & 255, len(body) >> 8])
        x = 0
        for b in h:
            x ^= b
        self._block(ord("H"), h + bytes([x]), 3000)
        x = 0
        for b in body:
            x ^= b
        self._block(ord("D"), bytes(body) + bytes([x]), 64)

    def turbo_end(self):
        self._block(ord("E"), b"", 3000)
        self._pilot(200)

    def silence(self, seconds):
        self.p.append(("gap", int(seconds * CPU_HZ)))

    # ---------------------------------------------------------------- out
    def cycles(self):
        return sum(v[1] if isinstance(v, tuple) else v * 8 for v in self.p)

    def seconds(self):
        return self.cycles() / CPU_HZ

    def tap(self):
        body = bytearray()
        for v in self.p:
            if isinstance(v, tuple):
                c = v[1]
                while c > 0:
                    k = min(c, 0xFFFFFF)
                    body += b"\0" + k.to_bytes(3, "little")
                    c -= k
            else:
                body.append(v)
        return b"C64-TAPE-RAW" + bytes([1, 0, 0, 0]) + len(body).to_bytes(4, "little") + bytes(body)

    def write(self, path):
        open(path, "wb").write(self.tap())


def turbo_bytes_per_second():
    return CPU_HZ / ((TURBO_0 + TURBO_1) / 2 * 8) / 8


# ---------------------------------------------------------------- reading back (for tests)
def pulses(path):
    """The pulses of a .TAP, in cycles."""
    d = open(path, "rb").read()
    assert d[:12] == b"C64-TAPE-RAW"
    n = int.from_bytes(d[16:20], "little")
    body, out, i = d[20:20 + n], [], 0
    while i < len(body):
        v = body[i]
        i += 1
        if v == 0:
            out.append(int.from_bytes(body[i:i + 3], "little"))
            i += 3
        else:
            out.append(v * 8)
    return out


def read_rom(ps, files=1):
    """The first KERNAL-recorded files of a tape -> ([(header, data)], the pulse after them).
    Each block's two copies are checked: their countdowns, parity, checksums, and that they
    agree.  (Turbo pulses all read as short ones here, so they look like leader.)"""
    def kind(c):
        v = c / 8
        return "S" if v < (ROM_S + ROM_M) / 2 else "M" if v < (ROM_M + ROM_L) / 2 else "L"
    k = [kind(c) for c in ps]
    n = len(k)
    i = 0
    copies = []
    while len(copies) < 4 * files:
        while i + 1 < n and not (k[i] == "L" and k[i + 1] == "M"):
            if k[i] != "S":
                raise ValueError("a stray pulse at %d" % i)
            i += 1
        if i + 1 >= n:
            raise ValueError("the tape ends inside the KERNAL's files")
        data = []
        while k[i] == "L" and k[i + 1] == "M":
            i += 2
            b, par = 0, 1
            for bit in range(9):
                pair = (k[i], k[i + 1])
                i += 2
                v = {("M", "S"): 1, ("S", "M"): 0}.get(pair)
                if v is None:
                    raise ValueError("a bad bit at pulse %d" % i)
                if bit < 8:
                    b |= v << bit
                    par ^= v
                elif v != par:
                    raise ValueError("a parity error at pulse %d" % i)
            data.append(b)
        if (k[i], k[i + 1]) != ("L", "S"):
            raise ValueError("no end mark at pulse %d" % i)
        i += 2
        copies.append(data)
    out = []
    for c in range(0, len(copies), 2):
        a, b = copies[c], copies[c + 1]
        assert a[:9] == list(range(0x89, 0x80, -1)), "the first copy's countdown"
        assert b[:9] == list(range(0x09, 0x00, -1)), "the second copy's countdown"
        assert a[9:] == b[9:], "the two copies differ"
        x = 0
        for v in a[9:-1]:
            x ^= v
        assert x == a[-1], "a checksum"
        out.append(bytes(a[9:-1]))
    return [(out[j], out[j + 1]) for j in range(0, len(out), 2)], i


def read_turbo(ps, start=0):
    """The turbo files from pulse start on -> [(name, address, data)], checked."""
    bits = [1 if c > TURBO_SPLIT else 0 for c in ps[start:] if c < 4096]
    i, n, out = 0, len(bits), []

    def byte():
        nonlocal i
        v = 0
        for _ in range(8):
            v = v << 1 | bits[i]
            i += 1
        return v

    def sync():
        nonlocal i
        reg = 0
        while i < n:
            reg = (reg << 1 | bits[i]) & 0xFF
            i += 1
            if reg == SYNC[0]:
                if byte() == SYNC[1]:
                    return True
                reg = 0
        return False
    while sync():
        kd = byte()
        if kd == ord("E"):
            return out
        assert kd == ord("H"), "a header expected"
        h = [byte() for _ in range(21)]
        x = 0
        for v in h[:-1]:
            x ^= v
        assert x == h[-1], "a header's checksum"
        name = bytes(h[:16]).rstrip(b"\0").decode("ascii")
        addr, ln = h[16] | h[17] << 8, h[18] | h[19] << 8
        assert sync() and byte() == ord("D"), "a data packet expected"
        data = bytes(byte() for _ in range(ln))
        x = 0
        for v in data:
            x ^= v
        assert byte() == x, "a data packet's checksum"
        out.append((name, addr, bytes(data)))
    raise ValueError("no end of tape")


def rom_index(ps):
    """The KERNAL-recorded files on a tape (the save tape) -> [(name, pulse where its header's
    leader begins)], from the first copies of their header blocks (for tests: winding to a file)."""
    lo, hi = (ROM_S + ROM_M) / 2 * 8, (ROM_M + ROM_L) / 2 * 8
    k = bytearray(83 if c < lo else 77 if c < hi else 76 for c in ps)
    out, i, n, run = [], 0, len(k), 0
    while i + 1 < n:
        if k[i] == 83:                          # S: leader
            if run == 0:
                lead = i
            run += 1
            i += 1
            continue
        if not (k[i] == 76 and k[i + 1] == 77) or run < 100:
            run = 0
            i += 1
            continue
        start, run = lead, 0
        data = []
        while i + 1 < n and k[i] == 76 and k[i + 1] == 77 and len(data) < 210:
            i += 2
            b = 0
            for bit in range(9):
                if i + 1 >= n:
                    break
                v = 1 if (k[i], k[i + 1]) == (77, 83) else 0
                i += 2
                if bit < 8:
                    b |= v << bit
            data.append(b)
        if len(data) >= 9 + 21 and data[0] == 0x89 and data[9] in (1, 3, 4):
            out.append((bytes(data[14:30]).decode("latin1").rstrip(" "), start))
    return out
