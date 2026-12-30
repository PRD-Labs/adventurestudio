"""The words on gravestones (the graveyard plane, engine/grave.s).

adventure.json "stones": 22 lines of at most 38 letters - graves 1 to 20 (each time the same
character is buried they get the next), then the line for graves 21-254, then grave 255 (the
last: no body is buried, nothing is willing to come back)."""

N = 22
MAX = 38
LABELS = ["GRAVE %d" % n for n in range(1, 21)] + ["GRAVES 21-254", "GRAVE 255 (NO BODY)"]
DEFAULT = [
    "REST IN PEACE, BRAVE ADVENTURER.",
    "BACK SO SOON?",
    "THE DIGGER KNOWS THEM BY NAME.",
    "WE KEPT THE HOLE WARM FOR YOU.",
    "HAS ANYONE TRIED NOT DYING?",
    "ONE MORE FOR A FREE GRAVE.",
    "HERE LIES... OH, IT'S YOU AGAIN.",
    "THE WORMS HAVE STARTED A FAN CLUB.",
    "NINE LIVES. THAT WAS THE LAST.",
    "TEN GRAVES. THE PRIEST WANTS A WORD.",
    "WE'VE STOPPED BUYING FLOWERS.",
    "THE GHOSTS ASK YOU TO KEEP IT DOWN.",
    "UNLUCKY FOR SOME. MOSTLY FOR YOU.",
    "THE SHOVEL KNOWS THE WAY BY NOW.",
    "YOUR MOTHER HAS STOPPED VISITING.",
    "DEATH SENDS HIS REGARDS. AGAIN.",
    "PLEASE TAKE A NUMBER.",
    "THE BARD HAS GIVEN UP ON THE BALLAD.",
    "SEE YOU NEXT WEEK, PROBABLY.",
    "WE NAMED A PLOT AFTER YOU. THIS ONE.",
    "WE HAVE RUN OUT OF NICE THINGS TO SAY.",
    "WE HOPE YOU FINALLY FIND REST.",
]
assert len(DEFAULT) == N and all(len(s) <= MAX for s in DEFAULT)
RECORD = MAX + 1
AT = 0x5000                      # where the engine loads them (engine/grave.s STONES)


def lines(doc):
    got = list(doc.get("stones") or [])
    return [(str(got[i]) if i < len(got) and str(got[i]).strip() else DEFAULT[i]).upper()[:MAX] for i in range(N)]


def check(doc):
    """Problems (sentences)."""
    from .script import screen_codes
    out = []
    for i, s in enumerate(doc.get("stones") or []):
        if len(str(s)) > MAX:
            out.append("%s: at most %d letters (it has %d)" % (LABELS[i] if i < N else i, MAX, len(str(s))))
        try:
            screen_codes(str(s).upper())
        except Exception:
            out.append("%s: a letter the C64 can't show" % (LABELS[i] if i < N else i))
    return out


def file_bytes(doc):
    """The STONES file: 22 records of 39 bytes (screen codes, ended by $ff)."""
    from .script import screen_codes
    out = bytearray()
    for s in lines(doc):
        try:
            b = screen_codes(s)
        except Exception:
            b = b""
        out += (bytes(b[:MAX]) + b"\xff").ljust(RECORD, b"\xff")
    return bytes(out)
