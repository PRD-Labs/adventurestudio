"""
Saving work: project files and snapshots.

A module folder is the working copy: every screen writes its changes there when you save it.
On top of that:

  project file (.gbproj)   the whole module in one zip file - save it anywhere, send it to someone,
                           open it again later (it unpacks into a module folder).  Nothing needs
                           the original cartridge.
  snapshots                restore points kept inside the module (snapshots/*.zip).  One is taken
                           automatically before every cartridge build and before a restore, and you
                           can take your own with a label.  Restoring puts the module back exactly
                           as it was (the snapshots themselves are kept).

Building a cartridge never changes the module, so a snapshot or project file taken just before a
build is the exact source of that cartridge.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile

FORMAT = "goldbox-ef-project/1"
SNAP_DIR = "snapshots"
MANIFEST = "project.json"
AUTO_KEEP = 20                      # automatic snapshots kept (your own are never deleted)
SKIP_DIRS = {SNAP_DIR, "__pycache__"}


def _files(root):
    """Module files to save, as paths relative to root (snapshots and caches left out)."""
    out = []
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root)
        dirs[:] = sorted(x for x in dirs if not (rel == "." and x in SKIP_DIRS) and x != "__pycache__")
        for f in sorted(files):
            if f.endswith((".tmp", ".pyc")):
                continue
            out.append(os.path.normpath(os.path.join(rel, f)) if rel != "." else f)
    return out


def fingerprint(root):
    """Hash of every saved file of the module (to tell whether anything changed)."""
    h = hashlib.sha1()
    for rel in _files(root):
        h.update(rel.replace(os.sep, "/").encode())
        with open(os.path.join(root, rel), "rb") as f:
            h.update(hashlib.sha1(f.read()).digest())
    return h.hexdigest()


def _title(root):
    try:
        return json.load(open(os.path.join(root, "module.json"))).get("title", "")
    except (OSError, ValueError):
        return ""


def _write_zip(root, path, kind, label=""):
    files = _files(root)
    if "module.json" not in files:
        raise ValueError("%s is not a module folder (no module.json)" % root)
    man = {"format": FORMAT, "kind": kind, "title": _title(root), "label": label,
           "saved": datetime.datetime.now().isoformat(timespec="seconds"),
           "files": len(files), "fingerprint": fingerprint(root)}
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr(MANIFEST, json.dumps(man, indent=1))
        for rel in files:
            z.write(os.path.join(root, rel), "module/" + rel.replace(os.sep, "/"))
    with zipfile.ZipFile(tmp) as z:          # check it reads back before replacing anything
        bad = z.testzip()
        if bad:
            raise IOError("project file is damaged (%s)" % bad)
    os.replace(tmp, path)
    return man


def read_manifest(path):
    with zipfile.ZipFile(path) as z:
        man = json.loads(z.read(MANIFEST))
    if man.get("format") != FORMAT:
        raise ValueError("%s is not a Gold Box designer project" % path)
    return man


def _extract(path, dest):
    """Unpack a project / snapshot zip into folder dest (made or emptied by the caller)."""
    with zipfile.ZipFile(path) as z:
        if MANIFEST not in z.namelist():
            raise ValueError("%s is not a Gold Box designer project" % path)
        for info in z.infolist():
            n = info.filename
            if not n.startswith("module/") or n.endswith("/"):
                continue
            rel = n[len("module/"):]
            if rel.startswith(("/", "\\")) or ".." in rel.split("/"):
                raise ValueError("unsafe path in project file: %s" % n)
            out = os.path.join(dest, *rel.split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with z.open(info) as src, open(out, "wb") as f:
                shutil.copyfileobj(src, f)


# ----------------------------------------------------------------------------- project files
def save_project(module_or_root, path):
    """Write the whole module to one .gbproj file.  Returns the manifest."""
    root = getattr(module_or_root, "root", module_or_root)
    if not path.lower().endswith(".gbproj"):
        path += ".gbproj"
    man = _write_zip(root, path, "project")
    _remember(root, path, man["fingerprint"])
    return man


def open_project(path, dest=None):
    """Unpack a .gbproj into a module folder (default: next to the file) and return its path."""
    read_manifest(path)
    if dest is None:
        base = os.path.splitext(os.path.abspath(path))[0] + "_module"
        dest, n = base, 1
        while os.path.exists(dest) and os.listdir(dest):
            n += 1
            dest = "%s_%d" % (base, n)
    if os.path.exists(dest) and os.listdir(dest):
        raise ValueError("folder %s is not empty" % dest)
    os.makedirs(dest, exist_ok=True)
    _extract(path, dest)
    _remember(dest, os.path.abspath(path), read_manifest(path)["fingerprint"])
    return dest


def save_folder_as(module_or_root, dest):
    """Copy the module (with its snapshots) to a new folder."""
    root = getattr(module_or_root, "root", module_or_root)
    if os.path.exists(dest) and os.listdir(dest):
        raise ValueError("folder %s is not empty" % dest)
    shutil.copytree(root, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.tmp"))
    return dest


def _state_path(root):
    return os.path.join(root, SNAP_DIR, "state.json")


def _remember(root, path, fp):
    st = _state(root)
    st["project_file"] = os.path.abspath(path)
    st["project_fingerprint"] = fp
    os.makedirs(os.path.join(root, SNAP_DIR), exist_ok=True)
    json.dump(st, open(_state_path(root), "w"), indent=1)


def _state(root):
    try:
        return json.load(open(_state_path(root)))
    except (OSError, ValueError):
        return {}


def project_file(root):
    """The .gbproj this module was last saved to / opened from, or None."""
    p = _state(getattr(root, "root", root)).get("project_file")
    return p if p and os.path.exists(os.path.dirname(p) or ".") else None


def unsaved_since_project(root):
    """True when the module changed after the last project-file save (False when it never had one)."""
    root = getattr(root, "root", root)
    st = _state(root)
    return bool(st.get("project_file")) and st.get("project_fingerprint") != fingerprint(root)


# ----------------------------------------------------------------------------- snapshots
def _slug(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_")[:40]


def snapshot(module_or_root, label="", auto=False):
    """Save a restore point.  Unchanged since the newest snapshot -> nothing new is written
    (that one is returned).  Returns the snapshot info dict."""
    root = getattr(module_or_root, "root", module_or_root)
    d = os.path.join(root, SNAP_DIR)
    os.makedirs(d, exist_ok=True)
    fp = fingerprint(root)
    snaps = list_snapshots(root)
    if snaps and snaps[0]["fingerprint"] == fp and (auto or not label or snaps[0]["label"] == label):
        return snaps[0]
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    name = "%s_%s%s.zip" % (stamp, "auto_" if auto else "", _slug(label) or "snapshot")
    k = 2
    while os.path.exists(os.path.join(d, name)):
        name = "%s_%d_%s%s.zip" % (stamp, k, "auto_" if auto else "", _slug(label) or "snapshot")
        k += 1
    man = _write_zip(root, os.path.join(d, name), "auto" if auto else "snapshot", label)
    if auto:
        autos = [s for s in list_snapshots(root) if s["auto"]]
        for s in autos[AUTO_KEEP:]:
            os.remove(s["path"])
    man.update(name=name, path=os.path.join(d, name), auto=auto)
    return man


def list_snapshots(module_or_root):
    """Snapshots, newest first: dicts with name, path, label, saved, auto, fingerprint, size."""
    root = getattr(module_or_root, "root", module_or_root)
    d = os.path.join(root, SNAP_DIR)
    out = []
    if not os.path.isdir(d):
        return out
    for f in os.listdir(d):
        if not f.endswith(".zip"):
            continue
        p = os.path.join(d, f)
        try:
            man = read_manifest(p)
        except (ValueError, OSError, KeyError, zipfile.BadZipFile):
            continue
        man.update(name=f, path=p, auto=man.get("kind") == "auto", size=os.path.getsize(p))
        out.append(man)
    out.sort(key=lambda s: (s.get("saved", ""), os.path.getmtime(s["path"]), s["name"]), reverse=True)
    return out


def restore_snapshot(module_or_root, name):
    """Put the module back to snapshot `name` (a file name from list_snapshots).  The current
    state is snapshotted first, so a restore can itself be undone."""
    root = getattr(module_or_root, "root", module_or_root)
    path = os.path.join(root, SNAP_DIR, os.path.basename(name))
    read_manifest(path)
    snapshot(root, "before restore", auto=True)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(root)) as tmp:
        _extract(path, tmp)                       # unpack fully before touching the module
        if not os.path.exists(os.path.join(tmp, "module.json")):
            raise ValueError("snapshot has no module.json")
        for rel in _files(root):
            os.remove(os.path.join(root, rel))
        for d, dirs, files in os.walk(root, topdown=False):   # drop folders left empty
            if os.path.relpath(d, root).split(os.sep)[0] in SKIP_DIRS or d == root:
                continue
            if not os.listdir(d):
                os.rmdir(d)
        for rel in _files(tmp):
            out = os.path.join(root, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.move(os.path.join(tmp, rel), out)
    return path


def delete_snapshot(module_or_root, name):
    root = getattr(module_or_root, "root", module_or_root)
    os.remove(os.path.join(root, SNAP_DIR, os.path.basename(name)))
