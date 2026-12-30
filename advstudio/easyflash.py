"""
The EasyFlash cartridge build: the same game files as the disk build, in flash.

    bank 0      ROML: start-up code, the directory ($8100), the loader ($9F00, copied to $DF00)
                ROMH: the reset code (seen at $E000 at power-on)
    banks 1-63  the files, one after another, without their load addresses

The engine is the disk engine: its loadfile JMP is pointed at the cartridge's loader, which
falls back to the drive for anything not in flash - the saved game (SAVE), so a game is saved to
device 8.  An EasyFlash holds 1 MB: 63 banks of 16K for the files, 297 files at most.
"""
import os

from .goldbox.rom import Cartridge

BANK = 0x4000
FIRST_BANK = 1
BANKS = 64
DIR_AT = 0x0100                    # in bank 0 (ROML $8100)
DIR_ENTRY = 24
LOADER_AT = 0x1F00                 # in bank 0 (ROML $9F00)
MAX_FILES = (LOADER_AT - DIR_AT) // DIR_ENTRY - 1
CAPACITY = (BANKS - FIRST_BANK) * BANK
BOOT = os.path.join(os.path.dirname(__file__), "engine", "efboot.s")


class TooBig(Exception):
    pass


def fit(files):
    """(bytes used, capacity, files, max files) for the files (name -> PRG bytes)."""
    used = sum(max(0, len(d) - 2) for d in files.values())
    return used, CAPACITY, len(files), MAX_FILES


def make_crt(files, title, symbols):
    """files: name -> PRG bytes (as for the disk; GAME first).  symbols: the engine's (for
    the loader).  -> the .crt bytes.  Raises TooBig."""
    used, cap, n, nmax = fit(files)
    if n > nmax:
        raise TooBig("%d files: an EasyFlash directory holds %d" % (n, nmax))
    if used > cap:
        raise TooBig("the game takes %d KB: an EasyFlash holds %d KB for it (1 MB less the start-up "
                     "bank) - %d KB too much" % (used // 1024, cap // 1024, (used - cap + 1023) // 1024))
    from .asm6502 import Assembler
    a = Assembler({"FNAME": symbols["fname"], "FNLEN": symbols["fnlen"], "LDF": symbols["loadfile"],
                   "LDFDISK": symbols["ldf_disk"], "START": symbols["start"]})
    a.assemble_file(BOOT, 0x8000)
    mem, sym = a.mem, a.symbols
    if sym["efend"] > 0xE000:
        raise TooBig("the cartridge loader is too big")
    c = Cartridge()
    c.name = title.upper().encode("latin-1", "replace")[:32]
    fl = c.flash
    for k, v in mem.items():
        if 0x8000 <= k < 0xA000:
            fl[k - 0x8000] = v                     # bank 0 ROML
        elif 0xDF00 <= k < 0xE000:
            fl[LOADER_AT + k - 0xDF00] = v         # the loader, stored in ROML
        elif 0x0334 <= k < 0x0400:
            fl[0x2000 + 0x1E00 + k - 0x0334] = v   # RESTART's runner (efboot.s rsrun), at $BE00 in ROMH
        elif 0xA000 <= k < 0xBF00:
            fl[0x2000 + k - 0xA000] = v            # bank 0 ROMH at $A000 in 16K mode (the drive question)
        elif 0xE000 <= k <= 0xFFFF:
            fl[0x2000 + k - 0xE000] = v            # bank 0 ROMH (Ultimax at $E000)
    order = ["GAME"] + sorted(k for k in files if k != "GAME")
    pos = FIRST_BANK * BANK
    d = DIR_AT
    for name in order:
        data = files[name][2:]
        bank, off = divmod(pos, BANK)
        addr = 0x8000 + off
        fl[pos:pos + len(data)] = data
        nm = name.encode("latin-1")[:16].ljust(16, b"\0")
        fl[d:d + DIR_ENTRY] = nm + bytes([bank, addr & 0xFF, addr >> 8, len(data) & 0xFF, len(data) >> 8]) \
            + b"\0" * (DIR_ENTRY - 21)
        d += DIR_ENTRY
        pos += len(data)
    fl[d] = 0                                      # the end of the directory
    c.mark_used(0, 0x4000)
    if pos > FIRST_BANK * BANK:
        c.mark_used(FIRST_BANK * BANK, pos)
    return c.to_bytes(), {"used": used, "capacity": cap, "files": n, "banks": -(-pos // BANK),
                          "coldstart": sym["coldstart"], "flash": bytes(fl)}
