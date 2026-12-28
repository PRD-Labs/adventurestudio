"""
A small two-pass (well, multi-pass) 6502 assembler for the C64 engine.

Syntax
  label:            global label          @loop:   local label (belongs to the last global label)
  NAME = expr       constant              * = expr / .org expr   set the address
  lda #<table       immediate (< low byte, > high byte)
  lda (ptr),y  sta (ptr,x)  jmp (vector)  asl  asl a  bne @loop
  .byte 1,2,"text"  .word a,b   .fill count[,value]   .res count   .align n
  .text "abc"       PETSCII-ish ASCII bytes          .scr "abc"   C64 screen codes
  .include "file"   .incbin "file"
  ; comment
Expressions: $hex %bin 'c' decimal, labels, * (here), + - * / % & | ^ << >> ~, unary - < >, ( ).
"""
import os
import re

OPS = {
    "adc": {"imm": 0x69, "zp": 0x65, "zpx": 0x75, "abs": 0x6D, "absx": 0x7D, "absy": 0x79, "indx": 0x61, "indy": 0x71},
    "and": {"imm": 0x29, "zp": 0x25, "zpx": 0x35, "abs": 0x2D, "absx": 0x3D, "absy": 0x39, "indx": 0x21, "indy": 0x31},
    "asl": {"acc": 0x0A, "zp": 0x06, "zpx": 0x16, "abs": 0x0E, "absx": 0x1E},
    "bit": {"zp": 0x24, "abs": 0x2C},
    "bpl": {"rel": 0x10}, "bmi": {"rel": 0x30}, "bvc": {"rel": 0x50}, "bvs": {"rel": 0x70},
    "bcc": {"rel": 0x90}, "bcs": {"rel": 0xB0}, "bne": {"rel": 0xD0}, "beq": {"rel": 0xF0},
    "brk": {"imp": 0x00},
    "cmp": {"imm": 0xC9, "zp": 0xC5, "zpx": 0xD5, "abs": 0xCD, "absx": 0xDD, "absy": 0xD9, "indx": 0xC1, "indy": 0xD1},
    "cpx": {"imm": 0xE0, "zp": 0xE4, "abs": 0xEC},
    "cpy": {"imm": 0xC0, "zp": 0xC4, "abs": 0xCC},
    "dec": {"zp": 0xC6, "zpx": 0xD6, "abs": 0xCE, "absx": 0xDE},
    "eor": {"imm": 0x49, "zp": 0x45, "zpx": 0x55, "abs": 0x4D, "absx": 0x5D, "absy": 0x59, "indx": 0x41, "indy": 0x51},
    "clc": {"imp": 0x18}, "sec": {"imp": 0x38}, "cli": {"imp": 0x58}, "sei": {"imp": 0x78},
    "clv": {"imp": 0xB8}, "cld": {"imp": 0xD8}, "sed": {"imp": 0xF8},
    "inc": {"zp": 0xE6, "zpx": 0xF6, "abs": 0xEE, "absx": 0xFE},
    "jmp": {"abs": 0x4C, "ind": 0x6C},
    "jsr": {"abs": 0x20},
    "lda": {"imm": 0xA9, "zp": 0xA5, "zpx": 0xB5, "abs": 0xAD, "absx": 0xBD, "absy": 0xB9, "indx": 0xA1, "indy": 0xB1},
    "ldx": {"imm": 0xA2, "zp": 0xA6, "zpy": 0xB6, "abs": 0xAE, "absy": 0xBE},
    "ldy": {"imm": 0xA0, "zp": 0xA4, "zpx": 0xB4, "abs": 0xAC, "absx": 0xBC},
    "lsr": {"acc": 0x4A, "zp": 0x46, "zpx": 0x56, "abs": 0x4E, "absx": 0x5E},
    "nop": {"imp": 0xEA},
    "ora": {"imm": 0x09, "zp": 0x05, "zpx": 0x15, "abs": 0x0D, "absx": 0x1D, "absy": 0x19, "indx": 0x01, "indy": 0x11},
    "tax": {"imp": 0xAA}, "txa": {"imp": 0x8A}, "dex": {"imp": 0xCA}, "inx": {"imp": 0xE8},
    "tay": {"imp": 0xA8}, "tya": {"imp": 0x98}, "dey": {"imp": 0x88}, "iny": {"imp": 0xC8},
    "rol": {"acc": 0x2A, "zp": 0x26, "zpx": 0x36, "abs": 0x2E, "absx": 0x3E},
    "ror": {"acc": 0x6A, "zp": 0x66, "zpx": 0x76, "abs": 0x6E, "absx": 0x7E},
    "rti": {"imp": 0x40}, "rts": {"imp": 0x60},
    "sbc": {"imm": 0xE9, "zp": 0xE5, "zpx": 0xF5, "abs": 0xED, "absx": 0xFD, "absy": 0xF9, "indx": 0xE1, "indy": 0xF1},
    "sta": {"zp": 0x85, "zpx": 0x95, "abs": 0x8D, "absx": 0x9D, "absy": 0x99, "indx": 0x81, "indy": 0x91},
    "stx": {"zp": 0x86, "zpy": 0x96, "abs": 0x8E},
    "sty": {"zp": 0x84, "zpx": 0x94, "abs": 0x8C},
    "txs": {"imp": 0x9A}, "tsx": {"imp": 0xBA}, "pha": {"imp": 0x48}, "pla": {"imp": 0x68},
    "php": {"imp": 0x08}, "plp": {"imp": 0x28},
}
SIZES = {"imp": 1, "acc": 1, "imm": 2, "zp": 2, "zpx": 2, "zpy": 2, "rel": 2, "indx": 2, "indy": 2,
         "abs": 3, "absx": 3, "absy": 3, "ind": 3}


class AsmError(Exception):
    pass


def screen_code(ch):
    if ch == "£":
        return 28
    c = ord(ch)
    if 0x40 <= c <= 0x5F:
        return c - 0x40
    if 0x60 <= c <= 0x7F:
        return c - 0x60
    if 0x20 <= c <= 0x3F:
        return c
    return 0x20


class Assembler:
    def __init__(self, defines=None):
        self.defines = dict(defines or {})

    # ---------------------------------------------------------------- expressions
    TOKEN = re.compile(r"\s*(\$[0-9A-Fa-f]+|%[01]+|\d+|'.'|[A-Za-z_@.][A-Za-z0-9_.]*|<<|>>|[-+*/%&|^~()<>])")

    def value(self, text, allow_undef):
        toks = []
        pos = 0
        text = text.strip()
        while pos < len(text):
            m = self.TOKEN.match(text, pos)
            if not m:
                raise AsmError("bad expression: %s" % text)
            toks.append(m.group(1))
            pos = m.end()
        self._t, self._i, self._undef = toks, 0, False
        v = self._expr_or(allow_undef)
        if self._i != len(toks):
            raise AsmError("bad expression: %s" % text)
        return v, self._undef

    def _peek(self):
        return self._t[self._i] if self._i < len(self._t) else None

    def _next(self):
        t = self._peek()
        self._i += 1
        return t

    def _expr_or(self, u):
        v = self._expr_xor(u)
        while self._peek() == "|":
            self._next()
            v |= self._expr_xor(u)
        return v

    def _expr_xor(self, u):
        v = self._expr_and(u)
        while self._peek() == "^":
            self._next()
            v ^= self._expr_and(u)
        return v

    def _expr_and(self, u):
        v = self._expr_shift(u)
        while self._peek() == "&":
            self._next()
            v &= self._expr_shift(u)
        return v

    def _expr_shift(self, u):
        v = self._expr_add(u)
        while self._peek() in ("<<", ">>"):
            op = self._next()
            r = self._expr_add(u)
            v = v << r if op == "<<" else v >> r
        return v

    def _expr_add(self, u):
        v = self._expr_mul(u)
        while self._peek() in ("+", "-"):
            op = self._next()
            r = self._expr_mul(u)
            v = v + r if op == "+" else v - r
        return v

    def _expr_mul(self, u):
        v = self._unary(u)
        while self._peek() in ("*", "/", "%"):
            op = self._next()
            r = self._unary(u)
            if op == "*":
                v *= r
            elif r == 0:
                v = 0
            elif op == "/":
                v //= r
            else:
                v %= r
        return v

    def _unary(self, u):
        t = self._peek()
        if t == "-":
            self._next()
            return -self._unary(u)
        if t == "~":
            self._next()
            return ~self._unary(u) & 0xFFFF
        if t == "<":
            self._next()
            return self._unary(u) & 0xFF
        if t == ">":
            self._next()
            return (self._unary(u) >> 8) & 0xFF
        return self._atom(u)

    def _atom(self, u):
        t = self._next()
        if t is None:
            raise AsmError("expression ends early")
        if t == "(":
            v = self._expr_or(u)
            if self._next() != ")":
                raise AsmError("missing )")
            return v
        if t == "*":
            return self.pc
        if t.startswith("$"):
            return int(t[1:], 16)
        if t.startswith("%"):
            return int(t[1:], 2)
        if t[0].isdigit():
            return int(t)
        if t.startswith("'"):
            return ord(t[1])
        name = self._full(t)
        if name in self.symbols:
            return self.symbols[name]
        if u:
            self._undef = True
            return 0x1234
        raise AsmError("unknown symbol %s" % t)

    def _full(self, name):
        if name.startswith("@"):
            return self.scope + name
        return name

    # ---------------------------------------------------------------- source handling
    def load(self, path):
        out = []
        base = os.path.dirname(os.path.abspath(path))
        for n, line in enumerate(open(path).read().split("\n"), 1):
            st = line.strip()
            m = re.match(r'\.include\s+"([^"]+)"', st)
            if m:
                out += self.load(os.path.join(base, m.group(1)))
                continue
            out.append((path, n, line, base))
        return out

    @staticmethod
    def _strip_comment(line):
        out, q = [], False
        for i, c in enumerate(line):
            if c == '"':
                q = not q
            if c == ";" and not q:
                break
            out.append(c)
        return "".join(out).rstrip()

    @staticmethod
    def _split_args(s):
        parts, cur, q, depth = [], [], False, 0
        for c in s:
            if c == '"':
                q = not q
            if c == "," and not q and depth == 0:
                parts.append("".join(cur).strip())
                cur = []
                continue
            if not q:
                depth += c == "("
                depth -= c == ")"
            cur.append(c)
        if cur or parts:
            parts.append("".join(cur).strip())
        return parts

    # ---------------------------------------------------------------- assembly
    def assemble_file(self, path, origin=0x0801):
        return self.assemble_lines(self.load(path), origin)

    def assemble_text(self, text, origin=0x0801, name="<text>"):
        lines = [(name, n, l, os.getcwd()) for n, l in enumerate(text.split("\n"), 1)]
        return self.assemble_lines(lines, origin)

    def assemble_lines(self, lines, origin):
        self.symbols = dict(self.defines)
        sizes = {}
        for p in range(8):
            self.final = p > 0 and getattr(self, "_stable", False)
            changed = self._pass(lines, origin, sizes, emit=False)
            if not changed and p > 0:
                break
        out = self._pass(lines, origin, sizes, emit=True)
        return out

    def _pass(self, lines, origin, sizes, emit):
        self.pc = origin
        self.scope = ""
        self._seen = set()                  # names defined in this pass: a second one is an error
        mem = {}
        start = None
        changed = False
        old = dict(self.symbols)
        for idx, (path, n, raw, base) in enumerate(lines):
            line = self._strip_comment(raw)
            if not line.strip():
                continue
            try:
                self._line(line, idx, sizes, mem, emit, base)
            except AsmError as ex:
                raise AsmError("%s:%d: %s\n    %s" % (os.path.basename(path), n, ex, raw.strip()))
        for k, v in self.symbols.items():
            if old.get(k) != v:
                changed = True
        if emit:
            if not mem:
                return origin, b""
            lo, hi = min(mem), max(mem)
            data = bytearray(hi - lo + 1)
            for a, b in mem.items():
                data[a - lo] = b
            self.mem = mem
            return lo, bytes(data)
        return changed

    def _put(self, mem, emit, b):
        if emit:
            mem[self.pc] = b & 0xFF
        self.pc += 1

    def _line(self, line, idx, sizes, mem, emit, base):
        s = line.strip()
        # labels
        while True:
            m = re.match(r"^([A-Za-z_@][A-Za-z0-9_]*):\s*(.*)$", s)
            if not m:
                break
            name = m.group(1)
            if name.startswith("@"):
                name = self.scope + name
            else:
                self.scope = name
            if name in self._seen:
                raise AsmError("%s is defined twice" % name)
            self._seen.add(name)
            self.symbols[name] = self.pc
            s = m.group(2).strip()
            if not s:
                return
        m = re.match(r"^\*\s*=\s*(.+)$", s)
        if m:
            self.pc = self.value(m.group(1), not emit)[0]
            return
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", s)
        if m:
            v, und = self.value(m.group(2), not emit)
            if m.group(1) in self._seen:
                raise AsmError("%s is defined twice" % m.group(1))
            self._seen.add(m.group(1))
            self.symbols[m.group(1)] = v
            return
        if s.startswith("."):
            self._directive(s, mem, emit, base)
            return
        parts = s.split(None, 1)
        mn = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if mn not in OPS:
            raise AsmError("unknown instruction %s" % mn)
        modes = OPS[mn]
        mode, expr = self._mode(mn, arg, modes)
        if mode == "rel":
            v, und = self.value(expr, not emit)
            key = idx
            off = v - (self.pc + 2)
            if not und and not -128 <= off <= 127:
                if emit and sizes.get(key) != "long":
                    raise AsmError("branch out of range (%d)" % off)
                sizes[key] = "long"
            if sizes.get(key) == "long":          # too far: opposite branch over a JMP
                self._put(mem, emit, modes["rel"] ^ 0x20)
                self._put(mem, emit, 3)
                self._put(mem, emit, 0x4C)
                self._put(mem, emit, v & 0xFF)
                self._put(mem, emit, (v >> 8) & 0xFF)
                return
            self._put(mem, emit, modes["rel"])
            self._put(mem, emit, off & 0xFF)
            return
        if mode in ("imp", "acc"):
            self._put(mem, emit, modes[mode])
            return
        v, und = self.value(expr, not emit)
        if mode in ("abs", "absx", "absy"):
            zpmode = {"abs": "zp", "absx": "zpx", "absy": "zpy"}[mode]
            key = idx
            if sizes.get(key) == "abs" or und:
                sizes[key] = "abs"                     # forward references stay absolute
            elif 0 <= v < 256 and zpmode in modes:
                mode = zpmode
                sizes[key] = "zp"
        if mode not in modes:
            raise AsmError("%s does not support that addressing mode" % mn)
        self._put(mem, emit, modes[mode])
        if SIZES[mode] == 2:
            if emit and not 0 <= v < 256 and mode != "imm":
                raise AsmError("value $%X does not fit a byte" % v)
            if emit and mode == "imm" and not -128 <= v < 256:
                raise AsmError("immediate $%X does not fit a byte" % v)
            self._put(mem, emit, v & 0xFF)
        else:
            self._put(mem, emit, v & 0xFF)
            self._put(mem, emit, (v >> 8) & 0xFF)

    def _sticky(self, key):
        return False

    def _mode(self, mn, arg, modes):
        a = arg.strip()
        if not a:
            return ("imp" if "imp" in modes else "acc"), ""
        if a.lower() == "a" and "acc" in modes:
            return "acc", ""
        if "rel" in modes:
            return "rel", a
        if a.startswith("#"):
            return "imm", a[1:]
        m = re.match(r"^\((.+),\s*[xX]\)$", a)
        if m:
            return "indx", m.group(1)
        m = re.match(r"^\((.+)\),\s*[yY]$", a)
        if m:
            return "indy", m.group(1)
        if mn == "jmp" and re.match(r"^\(.+\)$", a):
            return "ind", a[1:-1]
        m = re.match(r"^(.+),\s*([xXyY])$", a)
        if m:
            return ("absx" if m.group(2) in "xX" else "absy"), m.group(1)
        return "abs", a

    def _directive(self, s, mem, emit, base):
        parts = s.split(None, 1)
        d = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""
        if d == ".org":
            self.pc = self.value(arg, not emit)[0]
        elif d in (".byte", ".text", ".scr", ".word"):
            for item in self._split_args(arg):
                if item.startswith('"') and item.endswith('"'):
                    for ch in item[1:-1]:
                        self._put(mem, emit, screen_code(ch) if d == ".scr" else ord(ch))
                    continue
                v = self.value(item, not emit)[0]
                if d == ".word":
                    self._put(mem, emit, v & 0xFF)
                    self._put(mem, emit, (v >> 8) & 0xFF)
                else:
                    self._put(mem, emit, v)
        elif d in (".fill", ".res"):
            a = self._split_args(arg)
            n = self.value(a[0], False)[0]
            val = self.value(a[1], not emit)[0] if len(a) > 1 else 0
            for _ in range(n):
                self._put(mem, emit, val)
        elif d == ".align":
            n = self.value(arg, False)[0]
            while self.pc % n:
                self._put(mem, emit, 0)
        elif d == ".incbin":
            p = arg.strip().strip('"')
            data = open(os.path.join(base, p), "rb").read()
            for b in data:
                self._put(mem, emit, b)
        elif d == ".assert":
            a = self._split_args(arg)
            m = re.match(r"^(.+?)\s*(<=|>=|==|!=|<|>)\s*(.+)$", a[0])
            if emit and m:
                l, r = self.value(m.group(1), False)[0], self.value(m.group(3), False)[0]
                ok = {"<": l < r, ">": l > r, "<=": l <= r, ">=": l >= r, "==": l == r, "!=": l != r}[m.group(2)]
                if not ok:
                    raise AsmError("assert failed: %s ($%X)" % (a[1] if len(a) > 1 else a[0], l))
            elif emit and not self.value(a[0], False)[0]:
                raise AsmError("assert failed: %s" % (a[1] if len(a) > 1 else a[0]))
        else:
            raise AsmError("unknown directive %s" % d)


def assemble(path, origin=0x0801, defines=None):
    a = Assembler(defines)
    start, data = a.assemble_file(path, origin)
    return start, data, a.symbols
