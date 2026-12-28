"""
ECL-C: a C-like source form for Gold Box ECL event scripts.

decompile(code, dialect, base, names)  -> source text
compile_source(text, dialect, base, names) -> bytes

The decompiler only ever produces constructs the compiler turns back into exactly the same
instructions, so an unchanged script compiles to the identical bytes.

Language summary
----------------
  entry main = main_start;        one of the 5 entry vectors at the top of every script
  label:                          jump target
  goto label;   sub_9A87();       GOTO, GOSUB
  return;   exit;
  var_4BFB = 5;                   SAVE         (var_XXXX = game variable at $XXXX)
  d = a + b;  d = b - a;  d = a * b;  d = a / b;  d = a & b;  d = a | b;
  d = random(n);                  0..n
  d = tbl[i];   tbl[i] = v;       GET_TABLE / SAVE_TABLE
  d = menu("YES", "NO");          horizontal menu, d = chosen item
  d = vmenu("PROMPT", "A", "B");  vertical menu
  on (v) goto a, b, c;            ON_GOTO        on (v) call a, b;  ON_GOSUB
  if (b < a) stmt;                COMPARE a, b + IF  (the engine compares the 2nd operand to the 1st)
  if (a == b && c == d) stmt;     COMPARE_AND
  if (...) { ... } else { ... }   compare + IF + GOTO pattern
  also if (b >= a) stmt;          IF only: re-tests the flags of the comparison just above
  if (flags != ) stmt;            IF only: flags set elsewhere (by &, |, a subroutine ...)
  print("TEXT");  combat();  picture(5); ...   every other command, by name
  @OP_41(1, var_4BFB);            any instruction in raw form
  data { 00 01 tbl_9A10: 02 }     bytes that are not code
Operands: 5 byte constant, w(300) word constant, var_4BFB / name / label variable or address,
          mem3(var_4BFB) alternate variable form, "TEXT" string, text(var_4BFB) string variable,
          str(0A1B2C) packed text bytes.
"""
import re

from .formats import (ECL_DIALECTS, text6_decode, text6_encode, ecl_scan, ECL_BASE)

ENTRY_NAMES = ["main", "search", "camp_check", "camp_interrupt", "init"]
NEG = {"==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">"}
IF_OPS = {"IF_EQ": "==", "IF_NE": "!=", "IF_LT": "<", "IF_GT": ">", "IF_LE": "<=", "IF_GE": ">="}
OP_IF = {v: k for k, v in IF_OPS.items()}
ARITH = {"ADD": "+", "SUBTRACT": "-", "MULTIPLY": "*", "DIVIDE": "/", "AND": "&", "OR": "|"}
JUMP_ROLE = {"GOTO", "GOSUB", "ON_GOTO", "ON_GOSUB"}
# instructions known not to touch the comparison flags (for 'also if' display only)
FLAG_SAFE = {"GOTO", "SAVE", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE", "RANDOM", "GET_TABLE", "SAVE_TABLE",
             "EXIT", "RETURN", "PRINT", "PRINTCLEAR", "PICTURE"}


class EclCError(Exception):
    pass


# ============================================================================ decompiler
class _Dec:
    def __init__(self, d, dialect, base, names):
        self.d = d
        self.ops = ECL_DIALECTS[dialect] if isinstance(dialect, str) else dialect
        self.base = base
        self.names = {int(k, 16) if isinstance(k, str) else k: v for k, v in (names or {}).items()}
        self.n = len(d)
        ins, _ = ecl_scan(d, self.ops, base)
        self.ins = ins
        self.at = {o: i for i, (o, op, a, L) in enumerate(ins)}
        self.owner = {}
        for o, op, a, L in ins:
            for k in range(o + 1, o + L):
                self.owner[k] = o
        self.name = lambda op: self.ops[op][0]
        self._label_pass()

    # -------------------------------------------------- labels
    def _label_pass(self):
        refs = {}            # offset -> count of references
        kinds = self.kinds = {}
        for o, op, args, L in self.ins:
            nm = self.name(op)
            for k, (t, v, raw) in enumerate(args):
                if t in (1, 2, 3, 0x81) and self.base <= v < self.base + self.n:
                    tgt = v - self.base
                    a = self.owner.get(tgt, tgt)
                    refs[a] = refs.get(a, 0) + 1
                    if nm == "GOSUB" or (nm == "ON_GOSUB" and k >= 2):
                        kinds.setdefault(a, "sub")
                    elif nm in ("GET_TABLE",) and k == 0 or nm == "SAVE_TABLE" and k == 1:
                        kinds.setdefault(a, "tbl")
                    elif nm in JUMP_ROLE:
                        kinds.setdefault(a, "L")
                    else:
                        kinds.setdefault(a, "dat")
        self.refs = refs
        labels = {}
        # entry vectors
        self.entries = []
        k = 0
        while k < len(self.ins) and k < 5 and self.ins[k][0] == k * 4 and self.name(self.ins[k][1]) == "GOTO" \
                and self.ins[k][2][0][0] == 1 and self.base <= self.ins[k][2][0][1] < self.base + self.n:
            tgt = self.ins[k][2][0][1] - self.base
            a = self.owner.get(tgt, tgt)
            if a not in labels:
                labels[a] = ENTRY_NAMES[k] if k < len(ENTRY_NAMES) else "entry%d" % k
            self.entries.append((ENTRY_NAMES[k] if k < len(ENTRY_NAMES) else "entry%d" % k, a, tgt - a))
            k += 1
        self.n_entries = k
        for a in sorted(refs):
            if a in labels:
                continue
            nm = self.names.get(self.base + a)
            if nm:
                labels[a] = nm
                continue
            pre = {"sub": "sub_", "tbl": "tbl_", "L": "L_", "dat": "dat_"}[kinds.get(a, "L")]
            labels[a] = "%s%04X" % (pre, self.base + a)
        self.labels = labels

    def addr_expr(self, v):
        """Operand value that lies inside the script -> label[+k]."""
        tgt = v - self.base
        a = self.owner.get(tgt, tgt)
        lab = self.labels.get(a, "L_%04X" % (self.base + a))
        return lab + ("+%d" % (tgt - a) if tgt != a else "")

    # -------------------------------------------------- operands
    def var(self, v):
        if self.base <= v < self.base + self.n:
            return self.addr_expr(v)
        nm = self.names.get(v)
        return nm if nm else "var_%04X" % v

    def operand(self, arg):
        t, v, raw = arg
        if t == 0:
            return str(v)
        if t == 0x80:
            s = v.rstrip("@")
            if text6_encode(s) != raw[2:]:
                s = v
                if text6_encode(s) != raw[2:]:
                    return "str(%s)" % raw[2:].hex().upper()
            return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
        if t == 1:
            return self.var(v)
        if t == 2:
            return "w(%s)" % (self.addr_expr(v) if self.base <= v < self.base + self.n else ("0x%04X" % v if v > 255 else str(v)))
        if t == 3:
            return "mem3(%s)" % self.var(v)
        if t == 0x81:
            return "text(%s)" % self.var(v)
        raise EclCError("unknown operand type %r" % t)

    def target(self, arg):
        """Jump target operand: label when it is a plain in-range word, else raw operand."""
        t, v, raw = arg
        if t == 1 and self.base <= v < self.base + self.n:
            return self.addr_expr(v)
        return None

    # -------------------------------------------------- single statements
    def stmt(self, i):
        """Text for one instruction as a statement (no trailing newline), or None if it cannot stand alone."""
        o, op, args, L = self.ins[i]
        nm = self.name(op)
        A = [self.operand(a) for a in args]
        raw = "@%s(%s);" % (nm, ", ".join(A)) if args else "@%s;" % nm
        if nm.startswith("IF_"):
            return None
        if nm == "GOTO":
            t = self.target(args[0])
            return "goto %s;" % t if t else raw
        if nm == "GOSUB":
            t = self.target(args[0])
            return "%s();" % t if t and "+" not in t else raw
        if nm == "RETURN":
            return "return;"
        if nm == "EXIT":
            return "exit;"
        dest_ok = lambda a: a[0] in (1, 3, 0x81)
        if nm == "SAVE" and dest_ok(args[1]):
            return "%s = %s;" % (A[1], A[0])
        if nm in ARITH and dest_ok(args[2]):
            if nm == "SUBTRACT":
                return "%s = %s - %s;" % (A[2], A[1], A[0])
            return "%s = %s %s %s;" % (A[2], A[0], ARITH[nm], A[1])
        if nm == "RANDOM" and dest_ok(args[1]):
            return "%s = random(%s);" % (A[1], A[0])
        if nm == "GET_TABLE" and args[0][0] == 1 and dest_ok(args[2]):
            return "%s = %s[%s];" % (A[2], A[0], A[1])
        if nm == "SAVE_TABLE" and args[1][0] == 1:
            return "%s[%s] = %s;" % (A[1], A[2], A[0])
        if nm == "HORIZONTAL_MENU" and args[1][0] == 0 and dest_ok(args[0]):
            return "%s = menu(%s);" % (A[0], ", ".join(A[2:]))
        if nm == "VERTICAL_MENU" and args[2][0] == 0 and dest_ok(args[0]):
            return "%s = vmenu(%s);" % (A[0], ", ".join([A[1]] + A[3:]))
        if nm in ("ON_GOTO", "ON_GOSUB") and args[1][0] == 0:
            ts = [self.target(a) for a in args[2:]]
            if all(ts) and not any("+" in t for t in ts):
                return "on (%s) %s %s;" % (A[0], "goto" if nm == "ON_GOTO" else "call", ", ".join(ts))
        return "%s(%s);" % (nm.lower(), ", ".join(A))

    # -------------------------------------------------- conditions
    def cond_of(self, i):
        """If ins[i] starts a condition, return (n_instrs_before_IF, display_for_op(op)->str, if_index)."""
        nm = self.name(self.ins[i][1])
        if nm == "COMPARE" and i + 1 < len(self.ins) and self.name(self.ins[i + 1][1]) in IF_OPS \
                and self.ins[i + 1][0] not in self.labels:
            a, b = [self.operand(x) for x in self.ins[i][2]]
            return i + 1, (lambda op, a=a, b=b: "%s %s %s" % (b, op, a))
        if nm == "COMPARE_AND" and i + 1 < len(self.ins) and self.name(self.ins[i + 1][1]) in ("IF_EQ", "IF_NE") \
                and self.ins[i + 1][0] not in self.labels:
            a, b, c, d = [self.operand(x) for x in self.ins[i][2]]
            base = "%s == %s && %s == %s" % (a, b, c, d)
            return i + 1, (lambda op, s=base: s if op == "==" else "!(%s)" % s) if True else None
        return None

    # -------------------------------------------------- structuring
    def emit(self):
        out = []
        self.consumed = {}
        self.last_display = None
        # entries
        for k in range(self.n_entries):
            nm, a, plus = self.entries[k]
            out.append("entry %s = %s%s;" % (nm, self.labels[a], "+%d" % plus if plus else ""))
            self._consume(a)
        if self.n_entries:
            out.append("")
        # walk regions: contiguous code runs and data runs
        off = self.ins[self.n_entries][0] if self.n_entries < len(self.ins) else (self.ins[-1][0] + self.ins[-1][3] if self.ins else 0)
        if self.n_entries == 0:
            off = 0
        n = self.n
        while off < n:
            if off in self.at:
                i0 = self.at[off]
                i1 = i0
                while i1 + 1 < len(self.ins) and self.ins[i1 + 1][0] == self.ins[i1][0] + self.ins[i1][3]:
                    i1 += 1
                self.block(out, i0, i1 + 1, 0)
                off = self.ins[i1][0] + self.ins[i1][3]
            else:
                nxt = off
                while nxt < n and nxt not in self.at:
                    nxt += 1
                self.data(out, off, nxt)
                off = nxt
        return out

    def _consume(self, a):
        self.consumed[a] = self.consumed.get(a, 0) + 1

    def _label_line(self, out, a, ind):
        if a in self.labels and (self.refs.get(a, 0) > self.consumed.get(a, 0) or a in [e[1] for e in self.entries]):
            lab = self.labels[a]
            if lab.startswith("sub_") or self.kinds.get(a) == "sub" or a in [e[1] for e in self.entries]:
                out.append("")
            out.append("    " * max(0, ind - 1) + lab + ":")
            self.last_display = None

    def data(self, out, a, b):
        out.append("")
        line = "data {"
        for off in range(a, b):
            if off in self.labels:
                line += " %s:" % self.labels[off]
            line += " %02X" % self.d[off]
            if len(line) > 90:
                out.append(line)
                line = "    "
        out.append(line + " }")

    def end_offset(self, j):
        o, op, a, L = self.ins[j - 1]
        return o + L

    def block(self, out, lo, hi, ind):
        """Emit instructions [lo, hi) of one contiguous code run."""
        pad = "    " * ind
        i = lo
        while i < hi:
            o = self.ins[i][0]
            self._label_line(out, o, ind + 1 if ind else 0)
            nm = self.name(self.ins[i][1])
            c = self.cond_of(i)
            if c or nm in IF_OPS:
                if c:
                    k, disp = c
                    prefix = "if"
                else:
                    k = i
                    if self.last_display:
                        disp, prefix = self.last_display, "also if"
                    else:
                        disp, prefix = (lambda op: "flags %s" % op), "if"
                ifop = IF_OPS[self.name(self.ins[k][1])]
                j = k + 1
                if j >= hi or self.name(self.ins[j][1]) in IF_OPS or self.ins[j][0] in self.labels and \
                        self.refs.get(self.ins[j][0], 0) > 0:
                    # cannot fold: raw IF
                    if c:
                        out.append(pad + self.stmt(i) if self.stmt(i) else pad + self.raw(i))
                    out.append(pad + self.raw(k))
                    self.last_display = None if not c else self.last_display
                    i = k + 1
                    continue
                # block-if pattern: IF; GOTO T (forward, inside this run)
                jo, jop, jargs, jL = self.ins[j]
                blk = None
                if self.name(jop) == "GOTO" and jargs[0][0] == 1 and self.base <= jargs[0][1] < self.base + self.n:
                    T = jargs[0][1] - self.base
                    t = self.at.get(T)
                    end_hi = self.end_offset(hi)
                    if T > jo and ((t is not None and t < hi) or T == end_hi):
                        tidx = t if (t is not None and t < hi) else hi
                        if tidx > j + 1:
                            blk = (T, tidx)
                if blk:
                    T, t = blk
                    self._consume(T)
                    cond = disp(NEG[ifop])
                    # else?
                    b = t - 1
                    bo, bop, bargs, bL = self.ins[b]
                    els = None
                    if b > j + 1 and self.name(bop) == "GOTO" and bargs[0][0] == 1 and \
                            self.base <= bargs[0][1] < self.base + self.n:
                        M = bargs[0][1] - self.base
                        mi = self.at.get(M)
                        end_hi = self.end_offset(hi)
                        mi2 = mi if (mi is not None and mi < hi) else (hi if M == end_hi else None)
                        if M > T and mi2 is not None and t < mi2:
                            els = (M, mi2)
                    saved = self.last_display
                    out.append(pad + "%s (%s) {" % (prefix, cond))
                    if els:
                        M, mi = els
                        self._consume(M)
                        self.last_display = None
                        self.block(out, j + 1, b, ind + 1)
                        out.append(pad + "} else {")
                        self.last_display = None
                        self.block(out, t, mi, ind + 1)
                        out.append(pad + "}")
                        i = mi
                    else:
                        self.last_display = None
                        self.block(out, j + 1, t, ind + 1)
                        out.append(pad + "}")
                        i = t
                    self.last_display = None
                    continue
                s = self.stmt(j)
                if s is None:
                    if c:
                        out.append(pad + self.stmt(i))
                    out.append(pad + self.raw(k))
                    i = k + 1
                    continue
                if self.name(jop) == "GOTO" and jargs[0][0] == 1:
                    self._consume_target(jargs[0])
                out.append(pad + "%s (%s) %s" % (prefix, disp(ifop), s))
                self.last_display = disp if self.name(jop) in FLAG_SAFE else None
                i = j + 1
                continue
            s = self.stmt(i)
            out.append(pad + (s if s is not None else self.raw(i)))
            # remember the flag source for a following bare IF
            if nm in ("AND", "OR") and self.ins[i][2][2][0] in (1, 3):
                d = self.operand(self.ins[i][2][2])
                self.last_display = (lambda op, d=d: "0 %s %s" % (op, d))
            elif nm in ("COMPARE",):
                a, bb = [self.operand(x) for x in self.ins[i][2]]
                self.last_display = (lambda op, a=a, b=bb: "%s %s %s" % (b, op, a))
            elif nm not in FLAG_SAFE:
                self.last_display = None
            i += 1

    def _consume_target(self, arg):
        pass

    def raw(self, i):
        o, op, args, L = self.ins[i]
        nm = self.name(op)
        A = [self.operand(a) for a in args]
        return "@%s(%s);" % (nm, ", ".join(A)) if args else "@%s;" % nm


def decompile(code, dialect, base=ECL_BASE, names=None, title="", legend=None):
    """legend: {address: description} - explained in the header for the named variables the script uses."""
    dec = _Dec(bytes(code), dialect, base, names)
    lines = dec.emit()
    head = ["// %s  ECL-C (decompiled Gold Box event script)" % title,
            "// dialect %s, loaded at $%04X, %d bytes.  Compiles back to the same bytes when unchanged." % (
                dialect if isinstance(dialect, str) else "custom", base, len(code)),
            "// if (b < a) = compare + test; 'also if' re-tests the comparison above; 'flags' = set elsewhere.",
            ""]
    if legend:
        body = "\n".join(lines)
        used = []
        for a, nm in sorted(dec.names.items()):
            if a in legend and legend[a] and re.search(r"\b%s\b" % re.escape(nm), body):
                used.append("//   %-24s $%04X  %s" % (nm, a, legend[a]))
        if used:
            head[-1:] = ["// Variables (names and notes from events/names.json; rename with the editor or 'names'):"] + used + [""]
    return "\n".join(head + lines).rstrip() + "\n"


# ============================================================================ compiler
TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)|(?P<c1>//[^\n]*)|(?P<c2>/\*.*?\*/)|
    (?P<str>"(?:[^"\\\n]|\\.)*")|
    (?P<num>0[xX][0-9A-Fa-f]+|\$[0-9A-Fa-f]+|\d+)|
    (?P<id>@?[A-Za-z_][A-Za-z0-9_]*(?:\+\d+)?)|
    (?P<op>==|!=|<=|>=|&&|[-+*/&|<>!=(){}\[\];:,])
""", re.S | re.X)


class _Tok:
    def __init__(self, kind, val, line):
        self.kind, self.val, self.line = kind, val, line

    def __repr__(self):
        return "%s:%r" % (self.kind, self.val)


DATA_RE = re.compile(r"data\s*\{([^}]*)\}", re.S)


def _lex(text):
    toks, pos, line = [], 0, 1
    while pos < len(text):
        dm = DATA_RE.match(text, pos)
        if dm and (pos == 0 or not (text[pos - 1].isalnum() or text[pos - 1] == "_")):
            toks.append(_Tok("data", dm.group(1), line))
            line += dm.group(0).count("\n")
            pos = dm.end()
            continue
        m = TOKEN_RE.match(text, pos)
        if not m:
            raise EclCError("line %d: unexpected character %r" % (line, text[pos]))
        kind = m.lastgroup
        val = m.group(kind)
        if kind not in ("ws", "c1", "c2"):
            toks.append(_Tok(kind, val, line))
        line += val.count("\n")
        pos = m.end()
    toks.append(_Tok("eof", None, line))
    return toks


class _Comp:
    def __init__(self, text, dialect, base, names):
        self.ops = ECL_DIALECTS[dialect] if isinstance(dialect, str) else dialect
        self.by_name = {v[0]: k for k, v in self.ops.items()}
        self.base = base
        self.names = {}
        for k, v in (names or {}).items():
            self.names[v] = int(k, 16) if isinstance(k, str) else k
        self.toks = _lex(text)
        self.p = 0
        self.items = []          # ('label', name) | ('ins', op, [operands]) | ('data', bytes)
        self.auto = 0

    # -------------------------------------------------- token helpers
    def peek(self, k=0):
        return self.toks[self.p + k]

    def next(self):
        t = self.toks[self.p]
        self.p += 1
        return t

    def accept(self, val):
        if self.peek().val == val:
            self.p += 1
            return True
        return False

    def expect(self, val):
        t = self.next()
        if t.val != val:
            raise EclCError("line %d: expected %r, found %r" % (t.line, val, t.val))
        return t

    def err(self, msg, t=None):
        t = t or self.peek()
        raise EclCError("line %d: %s" % (t.line, msg))

    def newlab(self):
        self.auto += 1
        return "__auto%d" % self.auto

    # -------------------------------------------------- operands
    def addr(self):
        """Address expression: number | var_XXXX | name | label[+n] -> ('expr', base, plus)."""
        t = self.next()
        if t.kind == "num":
            v = t.val
            return ("abs", int(v[1:], 16) if v.startswith("$") else int(v, 0), 0)
        if t.kind != "id":
            self.err("address expected", t)
        name = t.val
        plus = 0
        if "+" in name:
            name, p = name.split("+", 1)
            plus = int(p)
        m = re.fullmatch(r"var_([0-9A-Fa-f]{1,4})", name)
        if m:
            return ("abs", int(m.group(1), 16) + plus, 0)
        if name in self.names:
            return ("abs", self.names[name] + plus, 0)
        return ("lab", name, plus)

    def operand(self):
        t = self.peek()
        if t.kind == "num":
            self.next()
            v = int(t.val[1:], 16) if t.val.startswith("$") else int(t.val, 0)
            if not 0 <= v <= 255:
                self.err("byte constant out of range (use w(...) for words)", t)
            return (0, v)
        if t.kind == "str":
            self.next()
            body = t.val[1:-1].encode().decode("unicode_escape")
            return (0x80, text6_encode(body))
        if t.kind == "id":
            if t.val in ("w", "mem3", "text", "str") and self.peek(1).val == "(":
                self.next()
                self.expect("(")
                if t.val == "str":
                    h = ""
                    while self.peek().val != ")":
                        h += self.next().val
                    self.expect(")")
                    try:
                        return (0x80, bytes.fromhex(h))
                    except ValueError:
                        self.err("str(...) needs hex bytes", t)
                a = self.addr()
                self.expect(")")
                return ({"w": 2, "mem3": 3, "text": 0x81}[t.val], a)
            return (1, self.addr())
        self.err("operand expected, found %r" % t.val, t)

    def operands(self):
        out = []
        self.expect("(")
        if not self.accept(")"):
            while True:
                out.append(self.operand())
                if self.accept(")"):
                    break
                self.expect(",")
        return out

    def ins(self, name, args):
        if name not in self.by_name:
            m = re.fullmatch(r"OP_([0-9A-F]{2})", name)
            if not m:
                self.err("unknown instruction %s" % name)
            op = int(m.group(1), 16)
        else:
            op = self.by_name[name]
        self.items.append(("ins", op, args, self.peek().line))

    # -------------------------------------------------- statements
    def program(self):
        while self.peek().kind != "eof":
            self.statement()
        return self.items

    def statement(self):
        t = self.peek()
        if t.kind == "id" and self.peek(1).val == ":" and t.val not in ("default",):
            self.next()
            self.next()
            self.items.append(("label", t.val))
            return
        if t.val == "{":
            self.next()
            while not self.accept("}"):
                if self.peek().kind == "eof":
                    self.err("missing }")
                self.statement()
            return
        if t.val == "entry":
            self.next()
            self.next()          # entry name (informational)
            self.expect("=")
            a = self.addr()
            self.expect(";")
            self.ins("GOTO", [(1, a)])
            return
        if t.val == "goto":
            self.next()
            a = self.addr()
            self.expect(";")
            self.ins("GOTO", [(1, a)])
            return
        if t.val in ("return", "exit"):
            self.next()
            self.expect(";")
            self.ins("RETURN" if t.val == "return" else "EXIT", [])
            return
        if t.kind == "data":
            self.next()
            buf = bytearray()
            for w in t.val.split():
                if w.endswith(":"):
                    if buf:
                        self.items.append(("data", bytes(buf)))
                        buf = bytearray()
                    self.items.append(("label", w[:-1]))
                elif re.fullmatch(r"[0-9A-Fa-f]{2}", w):
                    buf.append(int(w, 16))
                else:
                    self.err("hex byte or label: expected in data block, found %r" % w, t)
            if buf:
                self.items.append(("data", bytes(buf)))
            return
        if t.val == "on":
            self.next()
            self.expect("(")
            v = self.operand()
            self.expect(")")
            kind = self.next().val
            if kind not in ("goto", "call"):
                self.err("on (...) goto/call expected")
            tg = [(1, self.addr())]
            while self.accept(","):
                tg.append((1, self.addr()))
            self.expect(";")
            self.ins("ON_GOTO" if kind == "goto" else "ON_GOSUB", [v, (0, len(tg))] + tg)
            return
        if t.val == "if" or (t.val == "also" and self.peek(1).val == "if"):
            self.if_statement()
            return
        if t.kind == "id" and t.val.startswith("@"):
            self.next()
            name = t.val[1:]
            args = self.operands() if self.peek().val == "(" else []
            self.expect(";")
            self.ins(name, args)
            return
        if t.kind == "id" and self.peek(1).val == "(" and t.val not in ("w", "mem3", "text", "str"):
            self.next()
            name = t.val
            args = self.operands()
            self.expect(";")
            mn = name.upper()
            if mn in self.by_name and not name.startswith(("sub_", "L_", "tbl_", "dat_")) and name not in ENTRY_NAMES:
                self.ins(mn, args)
            else:
                if args:
                    self.err("a subroutine call takes no arguments: %s" % name, t)
                self.ins("GOSUB", [(1, ("lab", name, 0) if name not in self.names else ("abs", self.names[name], 0))])
            return
        # assignment / table store
        lhs = self.operand()
        if self.accept("["):
            idx = self.operand()
            self.expect("]")
            self.expect("=")
            v = self.operand()
            self.expect(";")
            self.ins("SAVE_TABLE", [v, lhs, idx])
            return
        self.expect("=")
        n = self.peek()
        if n.val in ("random", "menu", "vmenu") and self.peek(1).val == "(":
            self.next()
            args = self.operands()
            self.expect(";")
            if n.val == "random":
                self.ins("RANDOM", [args[0], lhs])
            elif n.val == "menu":
                self.ins("HORIZONTAL_MENU", [lhs, (0, len(args))] + args)
            else:
                self.ins("VERTICAL_MENU", [lhs, args[0], (0, len(args) - 1)] + args[1:])
            return
        a = self.operand()
        if self.accept("["):
            idx = self.operand()
            self.expect("]")
            self.expect(";")
            self.ins("GET_TABLE", [a, idx, lhs])
            return
        opt = self.peek().val
        if opt in ("+", "-", "*", "/", "&", "|"):
            self.next()
            b = self.operand()
            self.expect(";")
            name = {"+": "ADD", "-": "SUBTRACT", "*": "MULTIPLY", "/": "DIVIDE", "&": "AND", "|": "OR"}[opt]
            if name == "SUBTRACT":
                self.ins(name, [b, a, lhs])
            else:
                self.ins(name, [a, b, lhs])
            return
        self.expect(";")
        self.ins("SAVE", [a, lhs])

    def condition(self):
        """Returns (pre_instrs, op) where op is the flag tested when the condition is true."""
        if self.peek().val == "flags":
            self.next()
            op = self.next().val
            if op not in NEG:
                self.err("comparison operator expected after flags")
            return [], op
        neg = False
        if self.peek().val == "!" and self.peek(1).val == "(":
            self.next()
            self.next()
            neg = True
        a = self.operand()
        op = self.next().val
        if op not in NEG:
            self.err("comparison operator expected")
        b = self.operand()
        if self.accept("&&"):
            if op != "==":
                self.err("only == can be combined with &&")
            c = self.operand()
            self.expect("==")
            d = self.operand()
            if neg:
                self.expect(")")
            return [("COMPARE_AND", [a, b, c, d])], ("!=" if neg else "==")
        if neg:
            self.err("!(...) is only used with &&")
        return [("COMPARE", [b, a])], op

    def if_statement(self):
        also = False
        if self.peek().val == "also":
            self.next()
            also = True
        self.expect("if")
        self.expect("(")
        pre, op = self.condition()
        self.expect(")")
        if also:
            pre = []
        for nm, args in pre:
            self.ins(nm, args)
        if self.peek().val == "{":
            end = self.newlab()
            self.ins(OP_IF[NEG[op]], [])
            self.ins("GOTO", [(1, ("lab", end, 0))])
            self.statement()                      # the block
            if self.peek().val == "else":
                self.next()
                end2 = self.newlab()
                self.ins("GOTO", [(1, ("lab", end2, 0))])
                self.items.append(("label", end))
                self.statement()
                self.items.append(("label", end2))
            else:
                self.items.append(("label", end))
            return
        self.ins(OP_IF[op], [])
        n0 = len(self.items)
        self.statement()
        if len([x for x in self.items[n0:] if x[0] == "ins"]) != 1:
            self.err("a one-line if must control exactly one instruction (use { } for more)")

    # -------------------------------------------------- assembly
    def assemble(self):
        items = self.program()

        def enc(arg, labels, size_only):
            t, v = arg
            if t == 0:
                return bytes([0, v])
            if t == 0x80:
                if len(v) > 255:
                    raise EclCError("string too long")
                return bytes([0x80, len(v)]) + v
            kind, x, plus = v
            if kind == "abs":
                val = x + plus
            elif size_only:
                val = 0
            else:
                if x not in labels:
                    raise EclCError("undefined label %s" % x)
                val = self.base + labels[x] + plus
            return bytes([t, val & 255, (val >> 8) & 255])

        def build(labels, size_only):
            out = bytearray()
            lab = {}
            for it in items:
                if it[0] == "label":
                    if it[1] in lab:
                        raise EclCError("label %s defined twice" % it[1])
                    lab[it[1]] = len(out)
                elif it[0] == "data":
                    out += it[1]
                else:
                    _, op, args, line = it
                    name, ar = self.ops.get(op, ("OP_%02X" % op, None))
                    if isinstance(ar, int) and len(args) != ar:
                        raise EclCError("line %d: %s takes %d operand(s), got %d" % (line, name, ar, len(args)))
                    out.append(op)
                    for a in args:
                        out += enc(a, labels, size_only)
            return bytes(out), lab
        _, labels = build({}, True)
        code, _ = build(labels, False)
        return code


def compile_source(text, dialect, base=ECL_BASE, names=None):
    return _Comp(text, dialect, base, names).assemble()
