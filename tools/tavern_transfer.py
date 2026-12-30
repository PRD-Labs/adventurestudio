#!/usr/bin/env python3
"""
Characters waiting in taverns: list them, and move the ones free to travel into another
adventure's inbound tavern.

The files are the C64 game's own, as they are on the drive (with their load address):

    T<tavern name><0-9>         e.g. "TGREEN DRAGON0" (a PRG file)
    +0,1   load address ($A000)
    +2,3   "AC"
    +4     version: 5 (the game's now: with the character's 2 random bytes and afflictions;
           4, 3 and 2 are older games' files)
    +5     flags: bit 0 = the transfer marker - left in a transfer tavern
           ("transfer out" or "transfer in and out"), so free to go to another adventure
    +6..9  the adventure they were left in (its 8-digit mark, adventure.json "adventure_id")
    +10    the character: name (10 screen codes), class (0 fighter 1 priest 2 mage 3 thief),
           level, hit points, ... then their money, things, spells and the descriptions of
           their items, spells and kinds of magic (see engine/tavern.s)

An ordinary tavern only takes back characters of its own adventure.  A "transfer in and out"
tavern also takes characters of other adventures that carry the transfer marker.  So moving a
character to a new adventure is: copy their file to the new adventure's drive (or partition /
directory) under the name of that adventure's inbound tavern.

    tavern_transfer.py list FOLDER
    tavern_transfer.py move FOLDER "RED LION" TO_FOLDER "GREEN DRAGON"   (only marked ones)
"""
import os
import shutil
import sys

CLASSES = "FPMT"


def screen_to_text(b):
    return "".join(chr(c + 64) if 1 <= c <= 26 else chr(c) if 32 <= c < 64 else "?" for c in b).rstrip()


def read(path):
    d = open(path, "rb").read()
    if len(d) < 30 or d[2:4] != b"AC" or d[4] not in (2, 3, 4, 5, 6, 7):
        return None
    c = d[10:42]
    return {"file": os.path.basename(path), "transfer": bool(d[5] & 1), "adventure": d[6:10].hex(),
            "name": screen_to_text(c[0:10]), "class": CLASSES[c[10] & 3], "level": c[11]}


def characters(folder, tavern=None):
    out = []
    for f in sorted(os.listdir(folder)):
        if len(f) < 3 or f[0] != "T" or not f[-1].isdigit():
            continue
        if tavern and f[1:-1] != tavern.upper():
            continue
        r = read(os.path.join(folder, f))
        if r:
            r["tavern"] = f[1:-1]
            out.append(r)
    return out


def main(argv):
    if len(argv) >= 2 and argv[0] == "list":
        for r in characters(argv[1]):
            print("%-16s %-10s %s%-2d  adventure %s  %s" % (r["file"], r["name"], r["class"], r["level"],
                                                            r["adventure"], "MAY TRANSFER" if r["transfer"] else "stays"))
        return 0
    if len(argv) == 5 and argv[0] == "move":
        src, tav, dst, to = argv[1], argv[2], argv[3], argv[4].upper()
        taken = {f for f in os.listdir(dst)}
        for r in characters(src, tav):
            if not r["transfer"]:
                print("%s (%s) has no transfer marker: left" % (r["name"], r["file"]))
                continue
            free = [d for d in "0123456789" if "T%s%s" % (to, d) not in taken]
            if not free:
                print("the tavern %s is full" % to)
                break
            name = "T%s%s" % (to, free[0])
            shutil.move(os.path.join(src, r["file"]), os.path.join(dst, name))
            taken.add(name)
            print("%s -> %s" % (r["name"], name))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
