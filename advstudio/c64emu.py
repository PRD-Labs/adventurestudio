"""
A small C64 emulator for testing the engine: 6502 CPU, RAM, the $01 memory banking, the VIC-II
character modes rendered to an image, sprites, and the KERNAL file / keyboard routines replaced by
Python (files come from a folder that stands in for the disk drive).

    emu = C64(disk_dir)
    emu.load_prg("GAME") ; emu.run_basic_sys()
    emu.keys("w")         # queue keys (PETSCII)
    emu.run()             # runs until the engine waits for a key that isn't queued
    emu.screenshot("x.png")

There are no ROMs: BASIC and KERNAL are not emulated beyond the jump-table entries the engine
uses (SETLFS SETNAM OPEN CLOSE CHKIN CHKOUT CLRCHN CHRIN CHROUT LOAD SAVE GETIN READST).
"""
import os
import random

PALETTE = [(0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189), (139, 63, 150), (85, 160, 73),
           (64, 49, 141), (191, 206, 114), (139, 84, 41), (87, 66, 0), (184, 105, 98), (80, 80, 80),
           (120, 120, 120), (148, 224, 137), (120, 105, 196), (159, 159, 159)]

# flags
C, Z, I, D, B, U, V, N = 1, 2, 4, 8, 16, 32, 64, 128


class WaitKey(Exception):
    pass


class Halt(Exception):
    pass


def petscii_to_ascii(b):
    if 0x41 <= b <= 0x5A:
        return chr(b + 32)
    if 0xC1 <= b <= 0xDA:
        return chr(b - 0x80)
    return chr(b)


class C64:
    KERNAL = {0xFFBA: "SETLFS", 0xFFBD: "SETNAM", 0xFFC0: "OPEN", 0xFFC3: "CLOSE", 0xFFC6: "CHKIN",
              0xFFC9: "CHKOUT", 0xFFCC: "CLRCHN", 0xFFCF: "CHRIN", 0xFFD2: "CHROUT", 0xFFD5: "LOAD",
              0xFFD8: "SAVE", 0xFFE4: "GETIN", 0xFFB7: "READST", 0xFFE7: "CLALL", 0xFFDE: "RDTIM",
              0xFFB1: "LISTEN", 0xFF93: "SECOND", 0xFFAE: "UNLSN",
              0xFFB4: "TALK", 0xFF96: "TKSA", 0xFFA5: "ACPTR", 0xFFAB: "UNTLK"}

    # the KERNAL calls that go through a vector in RAM: the vector, and the ROM routine behind it
    VECTORS = {"OPEN": (0x031A, 0xF34A), "LOAD": (0x0330, 0xF4A5), "SAVE": (0x0332, 0xF5ED)}
    CORE = {0xF34A: "OPEN", 0xF4A5: "LOAD", 0xF5ED: "SAVE"}

    def __init__(self, disk_dir, seed=1):
        # a real C64 switches on with whatever its RAM happens to hold: random here, so the game
        # can never count on memory it hasn't written (C64EMU_RAMSEED=n repeats one start-up)
        rs = os.environ.get("C64EMU_RAMSEED") or str(random.SystemRandom().randrange(1 << 30))
        self.ram_seed = rs
        self.ram = bytearray(65536) if rs == "zero" else bytearray(random.Random(int(rs)).randbytes(65536))
        self.io = bytearray(4096)
        self.color = bytearray(1024)
        self.ram[0] = 0x2F
        self.ram[1] = 0x37
        self.disk = disk_dir
        self.cwd = []           # a CMD drive's current subdirectory (CD), as folders of the disk's
        self.printed = bytearray()      # what went out through CHROUT (programs without a screen of their own)
        self.a = self.x = self.y = 0
        self.sp = 0xFF
        self.p = U | I
        self.pc = 0
        self.cycles = 0
        self.steps = 0
        self.keyq = []
        self.reu = None                         # a RAM Expansion Unit (attach_reu)
        self.reu_regs = bytearray(16)
        self.reu_log = []
        self.rng = random.Random(seed)
        self.lfs = (0, 8, 0)
        self.name = b""
        self.files = {}         # lfn -> (mode, data, pos, name)
        self.chan_in = 0
        self.status = 0
        self.log = []
        self.io[0x11] = 0x1B
        self.io[0x18] = 0x15
        self.ram[0xBA] = 8
        self.trace = False
        self.ef = None              # an EasyFlash cartridge: its 1 MB of flash
        self.ef_bank = 0
        self.ef_ctrl = 4
        self.ef_ram = bytearray(256)
        self.ops = self._build()

    def attach_easyflash(self, flash):
        """Plug in an EasyFlash (flash: 64 x 16K).  boot_easyflash() starts it."""
        self.ef = bytes(flash)

    def boot_easyflash(self, coldstart):
        """Start the cartridge at its CBM80 entry, as the KERNAL would after a reset (the
        KERNAL's set-up routines are not emulated: they return at once)."""
        self.kernal_ram(0)
        for a in (0xFDA3, 0xFD50, 0xFD15, 0xFF5B):
            self.ram[a] = 0x60
        self.ram[0xE394] = 0                    # (no BASIC cold start to call here)
        self.ef_ctrl, self.ef_bank = 6, 0
        self.ram[1] = 0x37
        self.pc = coldstart

    # ---------------------------------------------------------------- memory
    # ---------------------------------------------------------------- the REU (1700/1764/1750)
    def attach_reu(self, size=512 * 1024):
        """A RAM Expansion Unit at $DF00: its DMA does stash, fetch, swap and verify at once
        (the $FF00 trigger isn't emulated)."""
        self.reu = bytearray(size)
        self.reu_regs = bytearray(16)
        self.reu_regs[0] = 0x10                 # (256K chips or more)

    def _reu_go(self, cmd):
        r = self.reu_regs
        ca = r[2] | r[3] << 8
        ra = r[4] | r[5] << 8 | r[6] << 16
        n = (r[7] | r[8] << 8) or 0x10000
        kind = cmd & 3
        fix_c, fix_r = r[10] & 0x80, r[10] & 0x40
        size = len(self.reu)
        ca0, ra0 = ca, ra
        for _ in range(n):
            rr = ra % size
            if kind == 0:
                self.reu[rr] = self.read(ca)
            elif kind == 1:
                self.write(ca, self.reu[rr])
            elif kind == 2:
                v = self.read(ca)
                self.write(ca, self.reu[rr])
                self.reu[rr] = v
            else:
                if self.reu[rr] != self.read(ca):
                    r[0] |= 0x20
                    break
            if not fix_c:
                ca = (ca + 1) & 0xFFFF
            if not fix_r:
                ra += 1
        self.reu_log.append(("STASH", "FETCH", "SWAP", "VERIFY")[kind] + " $%04X <-> REU $%05X, %d" % (ca0, ra0, n))
        r[0] |= 0x40                            # end of block
        if not cmd & 0x20:                      # (no autoload: the registers move on)
            r[2], r[3] = ca & 255, ca >> 8
            r[4], r[5], r[6] = ra & 255, (ra >> 8) & 255, (ra >> 16) & 255
            r[7], r[8] = 1, 0
        r[1] = cmd & 0x7F

    def read(self, a):
        if self.ef is not None and 0x8000 <= a < 0xC000 and self.ef_ctrl in (6, 7):
            if a < 0xA000:
                if self.ram[1] & 3 == 3:
                    return self.ef[self.ef_bank * 0x4000 + a - 0x8000]
            elif self.ef_ctrl == 7 and self.ram[1] & 2:
                return self.ef[self.ef_bank * 0x4000 + a - 0x8000]
        if self.ef is not None and 0xDF00 <= a <= 0xDFFF and (self.ram[1] & 3) and (self.ram[1] & 4):
            return self.ef_ram[a - 0xDF00]
        if self.reu is not None and 0xDF00 <= a <= 0xDF0A and (self.ram[1] & 3) and (self.ram[1] & 4):
            v = self.reu_regs[a - 0xDF00]
            if a == 0xDF00:
                self.reu_regs[0] &= 0x1F            # (reading the status clears it)
            return v
        if 0xD000 <= a <= 0xDFFF and (self.ram[1] & 3) and (self.ram[1] & 4):
            if 0xD800 <= a <= 0xDBFF:
                return self.color[a - 0xD800] | 0xF0
            r = a & 0x0FFF
            if r == 0x41B:
                return self.rng.randrange(256)
            if r == 0x012:
                self.io[0x12] = (self.io[0x12] + 7) & 0xFF
                return self.io[0x12]
            if 0xC00 <= r <= 0xCFF and (r & 0xF) == 1:
                return 0xFF
            return self.io[r]
        return self.ram[a]

    def write(self, a, v):
        if self.ef is not None and 0xDE00 <= a <= 0xDFFF and (self.ram[1] & 3) and (self.ram[1] & 4):
            if a >= 0xDF00:
                self.ef_ram[a - 0xDF00] = v
            elif a & 0xFF == 0:
                self.ef_bank = v & 0x3F
            elif a & 0xFF == 2:
                self.ef_ctrl = v & 0x07
            return
        if self.reu is not None and 0xDF00 <= a <= 0xDF0A and (self.ram[1] & 3) and (self.ram[1] & 4):
            if a > 0xDF00:
                self.reu_regs[a - 0xDF00] = v
                if a == 0xDF01 and v & 0x80 and v & 0x10:
                    self._reu_go(v)
            return
        if 0xD000 <= a <= 0xDFFF and (self.ram[1] & 3) and (self.ram[1] & 4):
            if 0xD800 <= a <= 0xDBFF:
                self.color[a - 0xD800] = v & 15
                return
            self.io[a & 0x0FFF] = v
            return
        self.ram[a] = v

    def rw(self, a):
        return self.read(a) | self.read((a + 1) & 0xFFFF) << 8

    # ---------------------------------------------------------------- stack / flags
    def push(self, v):
        self.ram[0x100 + self.sp] = v & 0xFF
        self.sp = (self.sp - 1) & 0xFF

    def pull(self):
        self.sp = (self.sp + 1) & 0xFF
        return self.ram[0x100 + self.sp]

    def nz(self, v):
        v &= 0xFF
        self.p = (self.p & ~(N | Z)) | (v & N) | (0 if v else Z)
        return v

    # ---------------------------------------------------------------- loading
    def load_prg(self, path):
        d = open(path, "rb").read()
        a = d[0] | d[1] << 8
        self.ram[a:a + len(d) - 2] = d[2:]
        return a, a + len(d) - 2

    def sys(self, addr, max_steps=None):
        self.pc = addr
        self.sp = 0xFD
        self.push(0xFF)          # returning from the program halts
        self.push(0xFE)
        self.ram[0xFFFF] = 0
        return self.run(max_steps)

    def kernal_ram(self, device):
        """What the KERNAL's start-up (RAMTAS and the rest) leaves in the low memory it owns:
        everything else keeps its random start-up contents."""
        self.ram[2:0x400] = bytes(0x3FE)
        self.ram[0x400:0x800] = bytes([32]) * 0x400
        self.ram[0x288] = 0x04
        self.ram[0x314:0x31A] = bytes([0x31, 0xEA, 0x66, 0xFE, 0x47, 0xFE])
        for a, v in self.VECTORS.values():                  # OPEN, LOAD and SAVE's vectors
            self.ram[a], self.ram[a + 1] = v & 0xFF, v >> 8
        self.ram[0xBA] = device

    def boot(self, prg="GAME"):
        """Load the program like LOAD"GAME",8 and RUN (finds the SYS address in the BASIC line)."""
        self.kernal_ram(8)
        path = os.path.join(self.disk, prg)
        start, end = self.load_prg(path)
        line = bytes(self.ram[start:start + 40])
        i = line.find(0x9E)
        num = ""
        for b in line[i + 1:]:
            if chr(b).isdigit():
                num += chr(b)
            elif num:
                break
        self.pc = int(num)
        self.sp = 0xFD
        self.push(0xFF)
        self.push(0xFE)

    # ---------------------------------------------------------------- input
    def keys(self, s):
        for ch in s:
            if isinstance(ch, int):
                self.keyq.append(ch)
            else:
                o = ord(ch)
                if 0x61 <= o <= 0x7A:
                    o -= 32
                self.keyq.append(o)

    KEY_RETURN, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT = 13, 145, 17, 157, 29

    # ---------------------------------------------------------------- KERNAL
    def _fname(self):
        n = self.name.decode("latin1")
        if ":" in n:
            n = n.split(":", 1)[1]
        n = n.split(",")[0]
        return n

    def kernal(self, name, direct=False):
        if name in self.VECTORS and not direct:
            va, rom = self.VECTORS[name]
            v = self.ram[va] | self.ram[va + 1] << 8
            if v != rom:                        # a program's own routine first (the 1541 start's)
                if name == "LOAD":
                    self.ram[0xC3], self.ram[0xC4] = self.x, self.y
                elif name == "SAVE":
                    z = self.a
                    self.ram[0xC1], self.ram[0xC2] = self.ram[z], self.ram[z + 1]
                    self.ram[0xAE], self.ram[0xAF] = self.x, self.y
                self.pc = v
                return
        if name == "SETLFS":
            self.lfs = (self.a, self.x, self.y)
            self.ram[0xB8], self.ram[0xBA], self.ram[0xB9] = self.a, self.x, self.y
        elif name == "SETNAM":
            ptr = self.x | self.y << 8
            self.name = bytes(self.ram[ptr:ptr + self.a])
            self.ram[0xB7], self.ram[0xBB], self.ram[0xBC] = self.a, self.x, self.y
        elif name == "LOAD":
            fn = self._fname()
            path = self._find(fn)
            if self.name[:1] == b"$":
                d = self._listing(self.name.decode("latin1")[1:].split(":", 1)[-1] if b":" in self.name else "")
                addr = 0x0401 if self.lfs[2] else (self.x | self.y << 8)
                self.ram[addr:addr + len(d) - 2] = d[2:]
                end = addr + len(d) - 2
                self.x, self.y = end & 0xFF, end >> 8
                self.p &= ~C
                self.log.append("LOAD $ -> $%04X-$%04X" % (addr, end))
            elif path is None:
                self.a = 4
                self.p |= C
                self.log.append("LOAD %s: not found" % fn)
            else:
                d = open(path, "rb").read()
                addr = (d[0] | d[1] << 8) if self.lfs[2] else (self.x | self.y << 8)
                body = d[2:]
                self.ram[addr:addr + len(body)] = body
                end = addr + len(body)
                self.x, self.y = end & 0xFF, end >> 8
                self.p &= ~C
                self.log.append("LOAD %s -> $%04X-$%04X" % (fn, addr, end))
        elif name == "SAVE":
            zp = self.a
            start = self.ram[zp] | self.ram[zp + 1] << 8
            end = self.x | self.y << 8
            fn = self._fname()
            if self._find(fn) and not self.name.startswith(b"@"):
                self.p |= C
                self.a = 0
                self.log.append("SAVE %s: file exists" % fn)
            else:
                with open(os.path.join(self._here(), fn), "wb") as f:
                    f.write(bytes([start & 0xFF, start >> 8]) + bytes(self.ram[start:end]))
                self.p &= ~C
                self.log.append("SAVE %s $%04X-$%04X" % (fn, start, end))
        elif name == "OPEN":
            lfn, dev, sa = self.lfs
            n = self.name.decode("latin1")
            if sa == 15:
                self.files[lfn] = ("cmd", self._dos(n), 0, n)
            else:
                p = self._find(self._fname())
                if p is None:
                    self.files[lfn] = ("r", b"", 0, n)
                    self.status = 0x42
                else:
                    self.files[lfn] = ("r", open(p, "rb").read(), 0, n)
            self.p &= ~C
        elif name == "CLOSE":
            self.files.pop(self.a, None)
            self.p &= ~C
        elif name == "CHKIN":
            self.chan_in = self.x
            self.p &= ~C
        elif name in ("CHKOUT", "CLRCHN", "CLALL"):
            if name == "CLRCHN":
                self.chan_in = 0
            self.p &= ~C
        elif name == "CHRIN":
            f = self.files.get(self.chan_in)
            if f:
                mode, data, pos, n = f
                if pos < len(data):
                    self.a = data[pos]
                    pos += 1
                    self.status = 0x40 if pos >= len(data) else 0
                    self.files[self.chan_in] = (mode, data, pos, n)
                else:
                    self.a = 13
                    self.status = 0x40
            else:
                self.a = 13
        elif name == "CHROUT":
            self.printed.append(self.a)
        elif name in ("TALK", "TKSA", "UNTLK"):
            if name == "TALK":
                self.ram[0x90] = 0
                self.log.append("ERROR CHANNEL READ")
        elif name == "ACPTR":                  # (the error channel: "00, OK,00,00" and its CR)
            self.a = 13
            self.ram[0x90] = 0x40
        elif name in ("LISTEN", "SECOND", "UNLSN"):
            # (the cartridge asks whether a drive answers: drive 8, the disk folder, does)
            if name == "LISTEN":
                self.ram[0x90] = 0 if self.a == 8 else 0x80
        elif name == "READST":
            self.a = self.status
        elif name == "GETIN":
            if not self.keyq:
                raise WaitKey()
            self.a = self.keyq.pop(0)
            self.nz(self.a)
            self.p &= ~C
        elif name == "RDTIM":
            # (no clock here: each look at the clock is taken as a jiffy gone by, so a wait on it -
            #  the boot splash - ends after as many looks as it waits jiffies)
            self.cycles += 16000
            t = self.cycles // 16000
            self.a, self.x, self.y = t & 0xFF, (t >> 8) & 0xFF, (t >> 16) & 0xFF
        # return from the routine
        lo = self.pull()
        hi = self.pull()
        self.pc = ((hi << 8) | lo) + 1

    def core(self, name):
        r = self.ram
        self.lfs = (r[0xB8], r[0xBA], r[0xB9])
        p = r[0xBB] | r[0xBC] << 8
        self.name = bytes(r[p:p + r[0xB7]])
        if name == "LOAD":
            self.x, self.y = r[0xC3], r[0xC4]
        elif name == "SAVE":
            self.a = 0xC1
            self.x, self.y = r[0xAE], r[0xAF]
        self.kernal(name, direct=True)

    def _here(self):
        return os.path.join(self.disk, *self.cwd)

    def _find(self, fn):
        fn = fn.strip()
        d = self._here()
        if not os.path.isdir(d):
            return None
        for f in os.listdir(d):
            if f.upper() == fn.upper() and os.path.isfile(os.path.join(d, f)):
                return os.path.join(d, f)
        return None

    @staticmethod
    def _match(pat, name):
        """A CBM DOS file pattern: * the rest, ? any one letter."""
        pat, name = pat.upper(), name.upper()
        for i, c in enumerate(pat):
            if c == "*":
                return True
            if i >= len(name) or (c != "?" and c != name[i]):
                return False
        return len(pat) == len(name)

    def _listing(self, pat):
        """LOAD"$" as a drive sends it: BASIC lines (dummy links) - the header, an entry a line
        (blocks, "NAME", PRG or DIR) and BLOCKS FREE."""
        out = bytearray([1, 4])
        def line(num, text):
            out.extend(bytes([1, 1, num & 255, num >> 8]) + text + b"\0")
        line(0, b'\x12"' + b"ADVENTURES".ljust(16) + b'" CM 1H')
        d = self._here()
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join(d, f)
            if pat and not self._match(pat, f):
                continue
            isdir = os.path.isdir(p)
            n = 0 if isdir else (os.path.getsize(p) + 253) // 254
            q = ('"' + f.upper() + '"').encode("latin1")
            line(n, b" " * (4 - len(str(n))) + q + b" " * (18 - len(q)) + (b"DIR" if isdir else b"PRG"))
        line(9999, b"BLOCKS FREE.")
        out += b"\0\0"
        return bytes(out)

    def _dos(self, n):
        """A command to a drive (channel 15): S scratch, CD (a CMD drive's directories)."""
        u = n.upper()
        if u.startswith("U0>M"):                   # (a 1571: one side or both)
            self.log.append("DRIVE %s" % n)
            return b"00, OK,00,00\r"
        if u.startswith("S0:") or u.startswith("S:"):
            for pat in n.split(":", 1)[1].split(","):
                d = self._here()
                for f in os.listdir(d) if os.path.isdir(d) else []:
                    if self._match(pat, f) and os.path.isfile(os.path.join(d, f)):
                        os.remove(os.path.join(d, f))
            self.log.append("SCRATCH %s" % n)
        elif u.startswith("CD"):
            a = n[2:]
            if a in ("\x5f", ":\x5f"):                 # (CD and the left arrow: up a level)
                self.cwd = self.cwd[:-1]
            elif a.startswith("//"):
                self.cwd = [x for x in a[2:].split("/") if x]
            else:
                want = a.lstrip(":").strip("/")
                d = self._here()
                for f in os.listdir(d):
                    if f.upper() == want.upper() and os.path.isdir(os.path.join(d, f)):
                        self.cwd = self.cwd + [f]
                        break
                else:
                    self.log.append("CD %s: no such directory" % a)
                    return b"39,DIRECTORY NOT FOUND,00,00\r"
            self.log.append("CD %s -> /%s" % (a, "/".join(self.cwd)))
        return b"00, OK,00,00\r"

    # ---------------------------------------------------------------- running
    def run(self, max_steps=None):
        """Run until the program waits for a key that isn't queued (returns 'key'), returns to
        the caller (returns 'halt'), or max_steps instructions have run (returns 'steps')."""
        ops = self.ops
        limit = max_steps if max_steps is not None else 1 << 62
        n = 0
        try:
            while n < limit:
                pc = self.pc
                if pc >= 0xFF00:
                    if pc == 0xFFFF:
                        return "halt"
                    if pc in self.KERNAL and self.ram[1] & 2:   # (only while the KERNAL ROM is in)
                        self.kernal(self.KERNAL[pc])
                        n += 1
                        continue
                elif 0xF34A <= pc <= 0xF5ED and pc in self.CORE and self.ram[1] & 2:  # the routines behind the vectors:
                    self.core(self.CORE[pc])               # their arguments in zero page
                    n += 1
                    continue
                op = self.read(pc)
                self.pc = (pc + 1) & 0xFFFF
                ops[op]()
                n += 1
        except WaitKey:
            # GETIN was called with no key: go back to the JSR so it is retried
            self.pc = (self.pull() | self.pull() << 8) + 1 - 3
            self.steps += n
            return "key"
        self.steps += n
        return "steps"

    def run_until_key(self, keys="", max_steps=50_000_000):
        self.keys(keys)
        r = self.run(max_steps)
        while r == "key" and self.keyq:
            r = self.run(max_steps)
        return r

    # ---------------------------------------------------------------- CPU
    def _build(self):
        t = [self._ill] * 256
        cpu = self

        def imm():
            v = cpu.read(cpu.pc)
            cpu.pc = (cpu.pc + 1) & 0xFFFF
            return v

        def zp():
            v = cpu.ram[cpu.pc] if cpu.pc < 0x8000 else cpu.read(cpu.pc)   # (code in a cartridge's ROM)
            cpu.pc = (cpu.pc + 1) & 0xFFFF
            return v

        def zpx():
            return (zp() + cpu.x) & 0xFF

        def zpy():
            return (zp() + cpu.y) & 0xFF

        def ab():
            v = cpu.read(cpu.pc) | cpu.read((cpu.pc + 1) & 0xFFFF) << 8
            cpu.pc = (cpu.pc + 2) & 0xFFFF
            return v

        def abx():
            return (ab() + cpu.x) & 0xFFFF

        def aby():
            return (ab() + cpu.y) & 0xFFFF

        def inx():
            z = (zp() + cpu.x) & 0xFF
            return cpu.ram[z] | cpu.ram[(z + 1) & 0xFF] << 8

        def iny():
            z = zp()
            return ((cpu.ram[z] | cpu.ram[(z + 1) & 0xFF] << 8) + cpu.y) & 0xFFFF

        modes = {"zp": zp, "zpx": zpx, "zpy": zpy, "abs": ab, "absx": abx, "absy": aby, "indx": inx, "indy": iny}

        def reg(name, opcodes, fn):
            for mode, code in opcodes.items():
                t[code] = fn(mode)

        # loads
        def ld(r):
            def mk(mode):
                if mode == "imm":
                    def f():
                        setattr(cpu, r, cpu.nz(imm()))
                else:
                    am = modes[mode]

                    def f():
                        setattr(cpu, r, cpu.nz(cpu.read(am())))
                return f
            return mk
        reg("lda", {"imm": 0xA9, "zp": 0xA5, "zpx": 0xB5, "abs": 0xAD, "absx": 0xBD, "absy": 0xB9, "indx": 0xA1, "indy": 0xB1}, ld("a"))
        reg("ldx", {"imm": 0xA2, "zp": 0xA6, "zpy": 0xB6, "abs": 0xAE, "absy": 0xBE}, ld("x"))
        reg("ldy", {"imm": 0xA0, "zp": 0xA4, "zpx": 0xB4, "abs": 0xAC, "absx": 0xBC}, ld("y"))

        def st(r):
            def mk(mode):
                am = modes[mode]

                def f():
                    cpu.write(am(), getattr(cpu, r))
                return f
            return mk
        reg("sta", {"zp": 0x85, "zpx": 0x95, "abs": 0x8D, "absx": 0x9D, "absy": 0x99, "indx": 0x81, "indy": 0x91}, st("a"))
        reg("stx", {"zp": 0x86, "zpy": 0x96, "abs": 0x8E}, st("x"))
        reg("sty", {"zp": 0x84, "zpx": 0x94, "abs": 0x8C}, st("y"))

        def alu(fn):
            def mk(mode):
                if mode == "imm":
                    def f():
                        fn(imm())
                else:
                    am = modes[mode]

                    def f():
                        fn(cpu.read(am()))
                return f
            return mk

        def adc(v):
            if cpu.p & D:
                lo = (cpu.a & 15) + (v & 15) + (cpu.p & C)
                hi = (cpu.a >> 4) + (v >> 4)
                if lo > 9:
                    lo += 6
                    hi += 1
                r = ((hi << 4) | (lo & 15))
                cpu.p = (cpu.p & ~(C | V | N | Z))
                if hi > 9:
                    r += 0x60
                    cpu.p |= C
                cpu.a = cpu.nz(r & 0xFF)
                return
            s = cpu.a + v + (cpu.p & C)
            cpu.p &= ~(C | V)
            if s > 255:
                cpu.p |= C
            if (~(cpu.a ^ v) & (cpu.a ^ s)) & 0x80:
                cpu.p |= V
            cpu.a = cpu.nz(s)

        def sbc(v):
            if cpu.p & D:
                b = 1 - (cpu.p & C)
                lo = (cpu.a & 15) - (v & 15) - b
                hi = (cpu.a >> 4) - (v >> 4)
                if lo < 0:
                    lo -= 6
                    hi -= 1
                if hi < 0:
                    hi -= 6
                r = ((hi << 4) | (lo & 15)) & 0xFF
                s = cpu.a - v - b
                cpu.p &= ~(C | V)
                if s >= 0:
                    cpu.p |= C
                cpu.a = cpu.nz(r)
                return
            adc(v ^ 0xFF)

        def cmp_(r):
            def f(v):
                x = getattr(cpu, r) - v
                cpu.p = (cpu.p & ~C) | (C if x >= 0 else 0)
                cpu.nz(x)
            return f

        def and_(v):
            cpu.a = cpu.nz(cpu.a & v)

        def ora(v):
            cpu.a = cpu.nz(cpu.a | v)

        def eor(v):
            cpu.a = cpu.nz(cpu.a ^ v)

        def bit(v):
            cpu.p = (cpu.p & ~(N | V | Z)) | (v & (N | V)) | (0 if cpu.a & v else Z)
        std = {"imm": None, "zp": None, "zpx": None, "abs": None, "absx": None, "absy": None, "indx": None, "indy": None}
        reg("adc", {"imm": 0x69, "zp": 0x65, "zpx": 0x75, "abs": 0x6D, "absx": 0x7D, "absy": 0x79, "indx": 0x61, "indy": 0x71}, alu(adc))
        reg("sbc", {"imm": 0xE9, "zp": 0xE5, "zpx": 0xF5, "abs": 0xED, "absx": 0xFD, "absy": 0xF9, "indx": 0xE1, "indy": 0xF1}, alu(sbc))
        reg("and", {"imm": 0x29, "zp": 0x25, "zpx": 0x35, "abs": 0x2D, "absx": 0x3D, "absy": 0x39, "indx": 0x21, "indy": 0x31}, alu(and_))
        reg("ora", {"imm": 0x09, "zp": 0x05, "zpx": 0x15, "abs": 0x0D, "absx": 0x1D, "absy": 0x19, "indx": 0x01, "indy": 0x11}, alu(ora))
        reg("eor", {"imm": 0x49, "zp": 0x45, "zpx": 0x55, "abs": 0x4D, "absx": 0x5D, "absy": 0x59, "indx": 0x41, "indy": 0x51}, alu(eor))
        reg("cmp", {"imm": 0xC9, "zp": 0xC5, "zpx": 0xD5, "abs": 0xCD, "absx": 0xDD, "absy": 0xD9, "indx": 0xC1, "indy": 0xD1}, alu(cmp_("a")))
        reg("cpx", {"imm": 0xE0, "zp": 0xE4, "abs": 0xEC}, alu(cmp_("x")))
        reg("cpy", {"imm": 0xC0, "zp": 0xC4, "abs": 0xCC}, alu(cmp_("y")))
        reg("bit", {"zp": 0x24, "abs": 0x2C}, alu(bit))

        def rmw(fn):
            def mk(mode):
                if mode == "acc":
                    def f():
                        cpu.a = fn(cpu.a)
                else:
                    am = modes[mode]

                    def f():
                        a = am()
                        cpu.write(a, fn(cpu.read(a)))
                return f
            return mk

        def asl(v):
            cpu.p = (cpu.p & ~C) | (C if v & 0x80 else 0)
            return cpu.nz(v << 1)

        def lsr(v):
            cpu.p = (cpu.p & ~C) | (v & 1)
            return cpu.nz(v >> 1)

        def rol(v):
            c = cpu.p & C
            cpu.p = (cpu.p & ~C) | (C if v & 0x80 else 0)
            return cpu.nz((v << 1) | c)

        def ror(v):
            c = cpu.p & C
            cpu.p = (cpu.p & ~C) | (v & 1)
            return cpu.nz((v >> 1) | (0x80 if c else 0))

        def inc(v):
            return cpu.nz(v + 1)

        def dec(v):
            return cpu.nz(v - 1)
        reg("asl", {"acc": 0x0A, "zp": 0x06, "zpx": 0x16, "abs": 0x0E, "absx": 0x1E}, rmw(asl))
        reg("lsr", {"acc": 0x4A, "zp": 0x46, "zpx": 0x56, "abs": 0x4E, "absx": 0x5E}, rmw(lsr))
        reg("rol", {"acc": 0x2A, "zp": 0x26, "zpx": 0x36, "abs": 0x2E, "absx": 0x3E}, rmw(rol))
        reg("ror", {"acc": 0x6A, "zp": 0x66, "zpx": 0x76, "abs": 0x6E, "absx": 0x7E}, rmw(ror))
        reg("inc", {"zp": 0xE6, "zpx": 0xF6, "abs": 0xEE, "absx": 0xFE}, rmw(inc))
        reg("dec", {"zp": 0xC6, "zpx": 0xD6, "abs": 0xCE, "absx": 0xDE}, rmw(dec))

        def br(mask, want):
            def f():
                off = imm()
                if bool(cpu.p & mask) == want:
                    cpu.pc = (cpu.pc + (off - 256 if off > 127 else off)) & 0xFFFF
            return f
        t[0x10], t[0x30] = br(N, False), br(N, True)
        t[0x50], t[0x70] = br(V, False), br(V, True)
        t[0x90], t[0xB0] = br(C, False), br(C, True)
        t[0xD0], t[0xF0] = br(Z, False), br(Z, True)

        def jmp():
            cpu.pc = ab()

        def jmpi():
            a = ab()
            cpu.pc = cpu.read(a) | cpu.read((a & 0xFF00) | ((a + 1) & 0xFF)) << 8

        def jsr():
            a = ab()
            r = (cpu.pc - 1) & 0xFFFF
            cpu.push(r >> 8)
            cpu.push(r & 0xFF)
            cpu.pc = a

        def rts():
            lo = cpu.pull()
            hi = cpu.pull()
            cpu.pc = (((hi << 8) | lo) + 1) & 0xFFFF

        def rti():
            cpu.p = cpu.pull() | U
            lo = cpu.pull()
            hi = cpu.pull()
            cpu.pc = (hi << 8) | lo

        def brk():
            raise Halt("BRK at $%04X" % ((cpu.pc - 1) & 0xFFFF))
        t[0x4C], t[0x6C], t[0x20], t[0x60], t[0x40], t[0x00] = jmp, jmpi, jsr, rts, rti, brk

        def flag(mask, on):
            def f():
                cpu.p = (cpu.p | mask) if on else (cpu.p & ~mask)
            return f
        t[0x18], t[0x38], t[0x58], t[0x78], t[0xB8], t[0xD8], t[0xF8] = (flag(C, 0), flag(C, 1), flag(I, 0), flag(I, 1),
                                                                          flag(V, 0), flag(D, 0), flag(D, 1))

        def tr(src, dst, setf=True):
            def f():
                v = getattr(cpu, src)
                setattr(cpu, dst, cpu.nz(v) if setf else v)
            return f
        t[0xAA], t[0x8A], t[0xA8], t[0x98], t[0xBA] = tr("a", "x"), tr("x", "a"), tr("a", "y"), tr("y", "a"), tr("sp", "x")
        t[0x9A] = tr("x", "sp", False)

        def incr(r, d):
            def f():
                setattr(cpu, r, cpu.nz(getattr(cpu, r) + d))
            return f
        t[0xE8], t[0xCA], t[0xC8], t[0x88] = incr("x", 1), incr("x", -1), incr("y", 1), incr("y", -1)

        def pha():
            cpu.push(cpu.a)

        def pla():
            cpu.a = cpu.nz(cpu.pull())

        def php():
            cpu.push(cpu.p | B | U)

        def plp():
            cpu.p = (cpu.pull() & ~B) | U

        def nop():
            pass
        t[0x48], t[0x68], t[0x08], t[0x28], t[0xEA] = pha, pla, php, plp, nop
        return t

    def _ill(self):
        raise Halt("illegal opcode $%02X at $%04X" % (self.read((self.pc - 1) & 0xFFFF), (self.pc - 1) & 0xFFFF))

    # ---------------------------------------------------------------- video
    def render(self):
        """The screen as a 320x200 list of palette indexes (border left out)."""
        dd00 = self.io[0xD00] if self.io[0xD02] else 3
        bank = (3 - (dd00 & 3)) * 0x4000
        d018 = self.io[0x18]
        screen = bank + ((d018 >> 4) & 15) * 0x400
        charset = bank + ((d018 >> 1) & 7) * 0x800
        d011, d016 = self.io[0x11], self.io[0x16]
        bmm, ecm, mcm = d011 & 0x20, d011 & 0x40, d016 & 0x10
        bg = [self.io[0x21] & 15, self.io[0x22] & 15, self.io[0x23] & 15, self.io[0x24] & 15]
        px = [[bg[0]] * 320 for _ in range(200)]
        if not d011 & 0x10:
            return px
        for row in range(25):
            for col in range(40):
                ci = row * 40 + col
                code = self.ram[screen + ci]
                cc = self.color[ci] & 15
                if bmm:
                    base = bank + (0x2000 if d018 & 8 else 0) + ci * 8
                    data = self.ram[base:base + 8]
                    hi_c, lo_c = code >> 4, code & 15
                    for y in range(8):
                        b = data[y]
                        line = px[row * 8 + y]
                        if mcm:
                            cols = (bg[0], hi_c, lo_c, cc)
                            for xx in range(4):
                                c = cols[(b >> (6 - 2 * xx)) & 3]
                                line[col * 8 + 2 * xx] = line[col * 8 + 2 * xx + 1] = c
                        else:
                            for xx in range(8):
                                line[col * 8 + xx] = hi_c if b & (0x80 >> xx) else lo_c
                    continue
                base = charset + code * 8
                data = self.ram[base:base + 8]
                for y in range(8):
                    b = data[y]
                    line = px[row * 8 + y]
                    if mcm and cc & 8:
                        cols = (bg[0], bg[1], bg[2], cc & 7)
                        for xx in range(4):
                            c = cols[(b >> (6 - 2 * xx)) & 3]
                            line[col * 8 + 2 * xx] = line[col * 8 + 2 * xx + 1] = c
                    else:
                        for xx in range(8):
                            line[col * 8 + xx] = cc if b & (0x80 >> xx) else bg[0]
        # sprites
        en = self.io[0x15]
        for s in range(7, -1, -1):
            if not en & (1 << s):
                continue
            ptr = self.ram[screen + 0x3F8 + s] * 64 + bank
            sx = self.io[s * 2] | (256 if self.io[0x10] & (1 << s) else 0)
            sy = self.io[s * 2 + 1]
            col = self.io[0x27 + s] & 15
            mc = self.io[0x1C] & (1 << s)
            for yy in range(21):
                y = sy - 50 + yy
                if not 0 <= y < 200:
                    continue
                bits = self.ram[ptr + yy * 3] << 16 | self.ram[ptr + yy * 3 + 1] << 8 | self.ram[ptr + yy * 3 + 2]
                for xx in range(24):
                    x = sx - 24 + xx
                    if not 0 <= x < 320:
                        continue
                    if mc:
                        v = (bits >> (22 - (xx & ~1))) & 3
                        if v:
                            px[y][x] = (0, self.io[0x25] & 15, col, self.io[0x26] & 15)[v]
                    elif bits & (1 << (23 - xx)):
                        px[y][x] = col
        return px

    def screenshot(self, path, scale=2):
        im = self.image(scale)
        im.save(path)
        return path

    def image(self, scale=2):
        """The screen (with a border) as a PIL image."""
        from PIL import Image
        px = self.render()
        border = self.io[0x20] & 15
        im = Image.new("RGB", (320 + 32, 200 + 32), PALETTE[border])
        data = [PALETTE[c] for line in px for c in line]
        inner = Image.new("RGB", (320, 200))
        inner.putdata(data)
        im.paste(inner, (16, 16))
        if scale != 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        return im

    # ---------------------------------------------------------------- snapshots (test play)
    _SNAP = ("a", "x", "y", "sp", "p", "pc", "cycles", "steps", "status", "chan_in", "lfs", "name", "ef_bank", "ef_ctrl")

    def snapshot(self):
        d = {k: getattr(self, k) for k in self._SNAP}
        d.update(ram=bytes(self.ram), io=bytes(self.io), color=bytes(self.color), ef_ram=bytes(self.ef_ram),
                 keyq=list(self.keyq), rng=self.rng.getstate(), files=dict(self.files),
                 reu=bytes(self.reu) if self.reu is not None else None, reu_regs=bytes(self.reu_regs))
        return d

    def restore(self, d):
        for k in self._SNAP:
            setattr(self, k, d[k])
        self.ram[:], self.io[:], self.color[:], self.ef_ram[:] = d["ram"], d["io"], d["color"], d["ef_ram"]
        self.keyq = list(d["keyq"])
        self.rng.setstate(d["rng"])
        self.files = dict(d["files"])
        if d.get("reu") is not None:
            self.reu = bytearray(d["reu"])
        self.reu_regs = bytearray(d.get("reu_regs", bytes(16)))

    MCFONT = 0x4C80

    def screen_text(self):
        """The text on screen (characters 0-63 of the font as screen codes), one line per row."""
        dd00 = self.io[0xD00] if self.io[0xD02] else 3
        bank = (3 - (dd00 & 3)) * 0x4000
        screen = bank + ((self.io[0x18] >> 4) & 15) * 0x400
        out = []
        if self.io[0x11] & 0x20:                  # bitmap screen: read the glyphs of the bitmap font
            bmap = bank + (0x2000 if self.io[0x18] & 8 else 0)
            glyphs = {}
            for c in range(64):
                g = bytes(self.ram[self.MCFONT + c * 8:self.MCFONT + c * 8 + 8])
                glyphs.setdefault(g, c)
            for row in range(25):
                s = ""
                for col in range(40):
                    g = bytes(self.ram[bmap + (row * 40 + col) * 8:bmap + (row * 40 + col) * 8 + 8])
                    c = glyphs.get(g)
                    if c is None:
                        s += "#"
                    elif c < 32:
                        s += chr(c + 64) if c else "@"
                    else:
                        s += chr(c)
                out.append(s.rstrip())
            return "\n".join(out)
        for row in range(25):
            s = ""
            for col in range(40):
                c = self.ram[screen + row * 40 + col]
                if c < 32:
                    s += chr(c + 64) if c else "@"
                elif c < 64:
                    s += chr(c)
                else:
                    s += " " if c in (0x60, 0xA0) else "#"
            out.append(s.rstrip())
        return "\n".join(out)
