"""Bump the build number and date in advstudio/version.py (run before packaging).

    python3 tools/stamp_version.py [DATE] [--stage "RELEASE CANDIDATE"]
The stage (BUG HUNT, RELEASE CANDIDATE, RELEASE; "" for none) stays as it is unless given."""
import datetime, os, re, sys

p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "advstudio", "version.py")
s = open(p).read()
args = sys.argv[1:]
if "--stage" in args:
    i = args.index("--stage")
    stage = args[i + 1].upper()
    del args[i:i + 2]
    s = re.sub(r'STAGE = "[^"]*"', 'STAGE = "%s"' % stage, s)
n = int(re.search(r"BUILD = (\d+)", s).group(1)) + 1
s = re.sub(r"BUILD = \d+", "BUILD = %d" % n, s)
s = re.sub(r'DATE = "[^"]*"', 'DATE = "%s"' % (args[0] if args else datetime.date.today().isoformat()), s)
open(p, "w").write(s)
print("build", n)
