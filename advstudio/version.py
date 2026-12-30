"""The studio's version: set each time a package is made (tools/stamp_version.py).
Shown in the main menu, the window titles and the test-play window, so you can tell at a glance
which build you are running."""
PUBLISHER = "PRD Labs"
VERSION = "1.1.0"
STAGE = "BUG HUNT"          # BUG HUNT until it is declared a RELEASE CANDIDATE, then RELEASE
BUILD = 64
DATE = "2026-12-31"


def text():
    return "v%s %s BUILD %d (%s)" % (VERSION, STAGE, BUILD, DATE) if STAGE else \
        "v%s BUILD %d (%s)" % (VERSION, BUILD, DATE)
