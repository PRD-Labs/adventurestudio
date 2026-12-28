"""
Money in pounds, shillings and pence: 12 pence (d) to the shilling (s), 20 shillings to the
pound (£), 240 pence to the pound.  Amounts are kept as pence.

    parse("£2 5s 6d") -> 606        parse("15s") -> 180        parse("7") -> 84 (a bare number
    fmt(606) -> "£2 5s 6d"          coins(606) -> (2, 5, 6)     counts as shillings)
"""
import re

PENNY, SHILLING, POUND = 1, 12, 240
# coins weigh by their value: £1 of coin weighs 1 lb to start with (an adventure can change it);
# bank notes weigh nothing


def parse(text):
    """'£2 5s 6d' (or 'L2 5s 6d', for keyboards without £), '2 pounds 5 shillings', '5s', '6d', '£3', '2/6' (2s 6d), '7' (7 shillings) -> pence."""
    t = (text or "").strip().lower().replace(",", " ")
    if not t:
        return 0
    m = re.fullmatch(r"(\d+)\s*/\s*(\d+|-)", t)                 # 2/6 = two and six
    if m:
        return int(m.group(1)) * SHILLING + (0 if m.group(2) == "-" else int(m.group(2)))
    if re.fullmatch(r"\d+", t):
        return int(t) * SHILLING
    total, pos = 0, 0
    pat = re.compile(r"\s*(?:[£l]\s*(\d+)|(\d+)\s*(£|l\b|pounds?\b|quid\b|sovereigns?\b|s\b|sh\b|shillings?\b|bob\b|"
                     r"d\b|pence\b|pennies\b|penny\b))")
    while pos < len(t):
        m = pat.match(t, pos)
        if not m:
            raise ValueError("write money like  £2 5s 6d (or L2 5s 6d),  15s  or  6d")
        if m.group(1):
            total += int(m.group(1)) * POUND
        else:
            n, u = int(m.group(2)), m.group(3)
            if u in ("£", "l") or u.startswith(("pound", "quid", "sovereign")):
                total += n * POUND
            elif u.startswith(("s", "bob")):
                total += n * SHILLING
            else:
                total += n
        pos = m.end()
    return total


def coins(pence):
    p, r = divmod(int(pence), POUND)
    return p, r // SHILLING, r % SHILLING


def fmt(pence):
    p, s, d = coins(pence)
    parts = []
    if p:
        parts.append("£%d" % p)
    if s:
        parts.append("%ds" % s)
    if d or not parts:
        parts.append("%dd" % d)
    return " ".join(parts)


def short(pence):
    """For price lists on the C64 screen: £2 5S 6D (screen codes have no lower case)."""
    return fmt(pence).upper()


def weight_lb(p, s, d, lb_per_pound=1.0):
    return (p + s / 20 + d / 240) * lb_per_pound


def till_coins(pence):
    """A shop's cash as coins a shop would hold: most in pounds, a good deal in shillings,
    some pence for change."""
    pounds = (pence * 5 // 10) // POUND
    rest = pence - pounds * POUND
    small = rest if rest <= 48 else 48 + (rest - 48) % SHILLING      # four shillings' worth in pence
    return pounds, (rest - small) // SHILLING, small


def written_coins(text):
    """The coins exactly as written, for a till: '300d' -> (0, 0, 300), '£1 10s 60d' -> (1, 10, 60).
    None when only pounds (or a bare number) are written: those are split the usual way (till_coins)."""
    t = (text or "").strip().lower().replace(",", " ")
    if not t or re.fullmatch(r"\d+|(\d+)\s*/\s*(\d+|-)", t):
        return None
    p = s = d = 0
    for m in re.finditer(r"(?<![a-z])[£l]\s*(\d+)|(\d+)\s*(£|l\b|pounds?\b|quid\b|sovereigns?\b|s\b|sh\b|"
                         r"shillings?\b|bob\b|d\b|pence\b|pennies\b|penny\b)", t):
        if m.group(1):
            p += int(m.group(1))
            continue
        n, u = int(m.group(2)), m.group(3)
        if u in ("£", "l") or u.startswith(("pound", "quid", "sovereign")):
            p += n
        elif u.startswith(("s", "bob")):
            s += n
        else:
            d += n
    if s == 0 and d == 0:
        return None
    return p, s, d


def fmt_coins(c):
    """(1, 10, 60) -> '£1 10s 60d' (not tidied into pounds)."""
    p, s, d = c
    out = (["£%d" % p] if p else []) + (["%ds" % s] if s else []) + (["%dd" % d] if d else [])
    return " ".join(out) or "0d"


def shop_till(sh):
    """A shop's till as coins: as the writer wrote them, or its cash split the usual way."""
    c = sh.get("cash_coins")
    if c:
        return tuple(max(0, min(65535, int(x))) for x in c)
    return till_coins(int(sh.get("cash_d", 5 * POUND)))


def parse_notes(text):
    """Notes in a till: '2 x £5, 4 x £1' (or '2 £5 4 £1', L for £) -> [£1 notes, £5 notes].
    Empty -> None (the usual: half the till's pounds as £1 notes)."""
    t = (text or "").strip().lower()
    if not t:
        return None
    got = [0, 0]
    rest = re.sub(r"(\d+)\s*(?:x\s*)?[£l]\s*([15])\b(?:\s*notes?)?",
                  lambda m: got.__setitem__(m.group(2) == "5", got[m.group(2) == "5"] + int(m.group(1))) or "", t)
    if re.sub(r"[\s,;and]+", "", rest) or max(got) > 255:
        raise ValueError("write notes like  2 x £5, 4 x £1  (at most 255 of each; none: 0 x £1)")
    return got


def fmt_notes(n):
    if n is None:
        return ""
    out = (["%d x £5" % n[1]] if n[1] else []) + (["%d x £1" % n[0]] if n[0] else [])
    return ", ".join(out) or "0 x £1"
