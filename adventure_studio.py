#!/usr/bin/env python3
"""
C64 Adventure Studio - design Gold Box style adventures (in the spirit of Unlimited Adventures)
and compile them into a Commodore 64 game that runs from a CMD HD (or any disk drive).

    python3 adventure_studio.py [project folder or .c64adv file]
"""
import os
import re
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageTk, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from advstudio import project as P            # noqa: E402
from advstudio import c64gfx as G             # noqa: E402
from advstudio import script as S             # noqa: E402
from advstudio import money as MONEY        # noqa: E402
from advstudio import shops as SHOPS         # noqa: E402

APP = "PRD Labs C64 Adventure Studio"
SPLASH_DEFAULT = "PRD Labs (default)"
BG, PANEL, FRAME = "#00006a", "#0a0a8a", "#3030c0"
FG, HI, CYAN, GREEN, RED, GREY = "#e0e0e0", "#ffff55", "#55ffff", "#55ff55", "#ff5555", "#8888bb"
FONT = ("Courier New", 11, "bold")
FONT_S = ("Courier New", 10)
FONT_T = ("Courier New", 15, "bold")
PAL = ["#%02x%02x%02x" % c for c in G.PALETTE]


# ============================================================================= widgets
def label(parent, text, fg=FG, font=FONT, **kw):
    return tk.Label(parent, text=text, bg=BG, fg=fg, font=font, **kw)


def button(parent, text, cmd, fg=FG, width=None):
    b = tk.Button(parent, text=text.upper(), command=cmd, bg=PANEL, fg=fg, font=FONT, relief="raised",
                  activebackground=FRAME, activeforeground=HI, bd=2)
    if width:
        b.config(width=width)
    return b


def entry(parent, var, width=20):
    return tk.Entry(parent, textvariable=var, width=width, bg="#000040", fg=HI, insertbackground=HI,
                    font=FONT, relief="sunken")


def listbox(parent, **kw):
    kw.setdefault("height", 12)
    return tk.Listbox(parent, bg="#000040", fg=FG, font=FONT, selectbackground=FRAME, selectforeground=HI,
                      activestyle="none", exportselection=False, **kw)


def boxed(parent, title=None):
    """A framed box with a title.  The title is the frame's own label (not a child widget), so
    what goes inside may be laid out with pack or grid."""
    if title:
        lab = tk.Label(parent, text=" %s " % title.upper(), bg=FRAME, fg=HI, font=FONT_S)
        return tk.LabelFrame(parent, labelwidget=lab, bg=BG, bd=2, relief="solid",
                             highlightbackground=FRAME, highlightthickness=0)
    return tk.Frame(parent, bg=BG, highlightbackground=FRAME, highlightthickness=2)


def on_select(lb, fn):
    """Call fn when the user picks a different row.  Tk also sends <<ListboxSelect>> when the
    program empties or refills a list; reacting to those made the screen refill the list again
    and again (the studio froze), so only a real change of selection counts."""
    state = {"last": None}

    def handler(_e=None):
        sel = tuple(lb.curselection())
        if not sel:
            state["last"] = None
            return
        if sel == state["last"]:
            return
        state["last"] = sel
        fn()
    lb.bind("<<ListboxSelect>>", handler)
    lb.sel_state = state
    return state


def combo(parent, values, var, width=14):
    c = ttk.Combobox(parent, values=values, textvariable=var, width=width, state="readonly")
    return c


# ============================================================================= application
class App(tk.Tk):
    def __init__(self, path=None):
        super().__init__()
        try:                                    # PRD Labs' icon, if the branding folder is there
            ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "branding", "prd_labs_icon.png")
            if os.path.exists(ico):
                self._icon = ImageTk.PhotoImage(Image.open(ico).resize((64, 64)))
                self.iconphoto(True, self._icon)
        except Exception:
            pass
        self.title(APP)
        self.configure(bg=BG)
        self.geometry("1180x760")
        self.project = None
        self.screen = None
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("TCombobox", fieldbackground="#000040", background=PANEL, foreground=HI)
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        self.title_lbl = label(top, APP.upper(), fg=HI, font=FONT_T)
        self.title_lbl.pack(side="left", padx=8, pady=4)
        self.proj_lbl = label(top, "NO ADVENTURE OPEN", fg=GREY)
        self.proj_lbl.pack(side="right", padx=8)
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=6)
        self.status = label(self, "", fg=CYAN, anchor="w")
        self.status.pack(fill="x", side="bottom", padx=8, pady=2)
        self.bind("<Control-s>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.show(MainMenu))
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.after(120000, self.autosave_tick)
        self.show(MainMenu)
        if path:
            self.open_path(path)

    # ---------------------------------------------------------------- screens
    def show(self, cls, *a):
        if self.screen is not None:
            if hasattr(self.screen, "leave") and self.screen.leave() is False:
                return
            self.screen.destroy()
        self.screen = cls(self.body, self, *a)
        self.screen.pack(fill="both", expand=True)
        self.fit()

    def fit(self):
        """Grow the window if a screen needs more room than it has (never past the display)."""
        try:
            self.update_idletasks()
            need_w, need_h = self.winfo_reqwidth(), self.winfo_reqheight()
            w, h = self.winfo_width(), self.winfo_height()
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            nw, nh = min(max(w, need_w), sw - 20), min(max(h, need_h), sh - 60)
            if (nw, nh) != (w, h) and w > 1 and h > 1:
                self.geometry("%dx%d" % (nw, nh))
        except Exception:
            pass

    def say(self, msg, colour=CYAN):
        self.status.config(text=msg.upper(), fg=colour)

    def changed(self):
        if self.project:
            self.project.mark()
            self.update_title()

    def update_title(self):
        if not self.project:
            self.proj_lbl.config(text="NO ADVENTURE OPEN", fg=GREY)
            return
        star = " *" if self.project.dirty else ""
        self.proj_lbl.config(text="%s%s" % (self.project.doc.get("title", "?"), star), fg=HI if star else GREEN)
        from advstudio import version as V
        self.title("%s %s - %s%s" % (APP, V.text(), os.path.basename(self.project.root), star))

    def need_project(self):
        if not self.project:
            messagebox.showinfo(APP, "Make a new adventure or open one first.")
            return False
        return True

    # ---------------------------------------------------------------- files
    def open_path(self, path):
        try:
            if path.lower().endswith(".c64adv"):
                dest = os.path.splitext(path)[0]
                n = 1
                while os.path.exists(dest) and os.listdir(dest):
                    n += 1
                    dest = "%s_%d" % (os.path.splitext(path)[0], n)
                pr = P.Project.import_file(path, dest)
            else:
                pr = P.Project(path)
        except Exception as ex:
            messagebox.showerror(APP, "Could not open it:\n%s" % ex)
            return
        if pr.has_autosave() and messagebox.askyesno(APP, "There is unsaved work from last time (autosave).\nBring it back?"):
            pr.restore_autosave()
            pr.mark()
        self.project = pr
        self.update_title()
        self.say("opened " + pr.root, GREEN)
        self.show(MainMenu)

    def save(self):
        if not self.project:
            return False
        if self.screen is not None and hasattr(self.screen, "commit"):
            self.screen.commit()
        try:
            self.project.save()
        except Exception as ex:
            messagebox.showerror(APP, "Saving failed:\n%s" % ex)
            return False
        self.update_title()
        self.say("saved %s" % self.project.root, GREEN)
        return True

    def autosave_tick(self):
        try:
            if self.project and self.project.dirty:
                if self.screen is not None and hasattr(self.screen, "commit"):
                    self.screen.commit()
                self.project.autosave()
                self.say("autosaved (your work is also kept if the program closes)", GREY)
        finally:
            self.after(120000, self.autosave_tick)

    def quit_app(self):
        if self.project and self.project.dirty:
            r = messagebox.askyesnocancel(APP, "Save the adventure before quitting?")
            if r is None:
                return
            if r and not self.save():
                return
        self.destroy()


# ============================================================================= main menu
class MainMenu(tk.Frame):
    ITEMS = [("NEW ADVENTURE", "new", False), ("OPEN ADVENTURE (FOLDER)", "open", False),
             ("OPEN PROJECT FILE (.C64ADV)", "openfile", False),
             ("IMPORT A FRUA MODULE (UNLIMITED ADVENTURES)", "frua", False), ("", None, False),
             ("ADVENTURE SETTINGS & PARTY", "settings", True), ("EDIT MAPS & EVENTS", "maps", True),
             ("EDIT MONSTERS", "monsters", True), ("EDIT ITEMS", "items", True), ("EDIT SHOPS", "shops", True),
             ("EDIT SPELLS", "spells", True), ("EDIT KINDS OF MAGIC", "magic", True),
             ("EDIT GRAVESTONES", "stones", True), ("EDIT PRICES", "prices", True),
             ("EDIT QUESTS", "quests", True), ("EDIT JOURNAL", "journal", True),
             ("EDIT TAVERNS", "taverns", True), ("EDIT TAVERN RUMOURS", "rumours", True),
             ("EDIT COMMON SCRIPTS (CALLED FROM ANY EVENT)", "common", True),
             ("EDIT NPCS AND HIRELINGS", "npcs", True),
             ("EDIT SECRET MARKS & CODE WHEEL", "wheel", True),
             ("CHECK ADVENTURE", "check", True),
             ("DRAW ART: WALLS, PICTURES, TILES, ICONS, FONT", "art", True), ("", None, False),
             ("SAVE (CTRL+S)", "save", True), ("SAVE AS NEW FOLDER", "saveas", True),
             ("EXPORT PROJECT FILE (.C64ADV)", "export", True), ("", None, False),
             ("COMPILE GAME FOR CMD HD / DISK", "build", True), ("TEST PLAY (C64 EMULATOR)", "play", True),
             ("QUIT", "quit", False)]

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        box = boxed(self)
        box.place(relx=0.5, rely=0.48, anchor="center")
        label(box, "PRD LABS", fg=GREY, font=FONT_S).pack(pady=(10, 0))
        label(box, "ADVENTURE STUDIO", fg=HI, font=FONT_T).pack()
        label(box, "GOLD BOX STYLE ADVENTURES FOR THE COMMODORE 64", fg=CYAN, font=FONT_S).pack()
        from advstudio import version as V
        label(box, V.text(), fg=GREY, font=FONT_S).pack(pady=(0, 8))
        self.lb = listbox(box, width=50, height=len(self.ITEMS))
        for text, key, needs in self.ITEMS:
            self.lb.insert("end", ("  " + text) if text else "")
            if needs and not app.project:
                self.lb.itemconfig("end", fg="#555588")
        self.lb.pack(padx=20, pady=6)
        self.lb.bind("<Return>", self.pick)
        self.lb.bind("<Double-Button-1>", self.pick)
        self.lb.focus_set()
        label(box, "ARROWS + ENTER OR DOUBLE-CLICK", fg=GREY, font=FONT_S).pack(pady=(0, 8))

    def pick(self, _e=None):
        sel = self.lb.curselection()
        if not sel:
            return
        text, key, needs = self.ITEMS[sel[0]]
        if key is None or (needs and not self.app.need_project()):
            return
        getattr(self, "do_" + key)()

    def do_new(self):
        d = filedialog.askdirectory(title="An empty folder for the new adventure")
        if not d:
            return
        if os.listdir(d):
            d = os.path.join(d, "my_adventure")
            n = 1
            while os.path.exists(d) and os.listdir(d):
                n += 1
                d = d.rstrip("0123456789_") + "_%d" % n
        sample = messagebox.askyesno(APP, "Start from the example adventure 'Example: The Goblin Crown'?\n\n"
                                          "YES: the manual's worked example - a small playable adventure\n"
                                          "     to take apart and learn from.\n"
                                          "NO: an empty adventure with one map.")
        try:
            pr = P.create(d, "MY ADVENTURE", sample=sample)
        except Exception as ex:
            messagebox.showerror(APP, str(ex))
            return
        self.app.project = pr
        self.app.update_title()
        self.app.say("new adventure in " + d, GREEN)
        self.app.show(MainMenu)

    def do_open(self):
        d = filedialog.askdirectory(title="Adventure folder (has adventure.json)")
        if d and os.path.exists(os.path.join(d, "adventure.json")):
            self.app.open_path(d)
        elif d:
            messagebox.showerror(APP, "That folder has no adventure.json.")

    def do_openfile(self):
        p = filedialog.askopenfilename(filetypes=[("Adventure project", "*.c64adv")])
        if p:
            self.app.open_path(p)

    def do_frua(self):
        """A FRUA design (NAME.DSN folder, a folder of them, or a .zip) -> a new studio adventure."""
        from advstudio import fruastudio
        if self.app.project and self.app.project.dirty:
            self.app.save()
        src = filedialog.askdirectory(title="The FRUA design: its NAME.DSN folder (or the FRUA folder)")
        if not src:
            return
        designs = fruastudio.find_designs(src)
        if not designs:
            messagebox.showerror(APP, "No FRUA design there.\n\nChoose the NAME.DSN folder of the design "
                                      "(it holds GEO001.DAT, GAME001.DAT ...).")
            return
        dsn = designs[0]
        if len(designs) > 1:
            names = [os.path.basename(d) for d in designs]
            ans = simple_ask(self, "Which design?  " + ", ".join(names), names[0])
            if not ans:
                return
            dsn = next((d for d in designs if os.path.basename(d).lower() == ans.strip().lower()), designs[0])
        dest = filedialog.askdirectory(title="Where to put the new adventure (a folder is made inside)")
        if not dest:
            return
        base = re.sub(r"\.dsn$", "", os.path.basename(os.path.normpath(dsn)), flags=re.I).lower() or "frua"
        out = os.path.join(dest, base)
        k = 2
        while os.path.exists(out) and os.listdir(out):
            out = os.path.join(dest, "%s_%d" % (base, k))
            k += 1
        self.app.say("importing %s ..." % os.path.basename(dsn), CYAN)
        self.update_idletasks()
        try:
            pr, report = fruastudio.import_design(dsn, out, log=lambda m: None)
        except Exception as ex:
            messagebox.showerror(APP, "Could not import the design:\n%s" % ex)
            return
        self.app.project = pr
        self.app.update_title()
        self.app.say("imported %s into %s" % (os.path.basename(dsn), out), GREEN)
        msg = open(os.path.join(out, "import_report.txt")).read().split("\n")
        short = "\n".join(msg[:2])
        if report:
            short += "\n\n%d things to look at (FRUA features the studio can't do) are listed in\n%s" % (
                len(report), os.path.join(out, "import_report.txt"))
        messagebox.showinfo(APP, short)
        self.app.show(MainMenu)

    def do_settings(self):
        self.app.show(SettingsScreen)

    def do_maps(self):
        self.app.show(MapScreen)

    def do_monsters(self):
        self.app.show(MonsterScreen)

    def do_shops(self):
        self.app.show(ShopScreen)

    def do_items(self):
        self.app.show(ItemScreen)

    def do_spells(self):
        self.app.show(SpellScreen)

    def do_magic(self):
        self.app.show(MagicScreen)

    def do_quests(self):
        self.app.show(QuestScreen)

    def do_journal(self):
        self.app.show(JournalScreen)

    def do_rumours(self):
        self.app.show(RumourScreen)

    def do_common(self):
        self.app.show(CommonScreen)

    def do_npcs(self):
        self.app.show(NpcScreen)

    def do_taverns(self):
        self.app.show(TavernScreen)

    def do_wheel(self):
        self.app.show(WheelScreen)

    def do_check(self):
        self.app.show(CheckScreen)

    def do_prices(self):
        self.app.show(PricesScreen)

    def do_stones(self):
        self.app.show(StonesScreen)

    def do_art(self):
        self.app.show(ArtScreen)

    def do_save(self):
        self.app.save()

    def do_saveas(self):
        d = filedialog.askdirectory(title="An empty folder for the copy")
        if not d:
            return
        try:
            self.app.project.save_as(d)
        except Exception as ex:
            messagebox.showerror(APP, str(ex))
            return
        self.app.update_title()
        self.app.say("now working in " + d, GREEN)

    def do_export(self):
        p = filedialog.asksaveasfilename(defaultextension=".c64adv", filetypes=[("Adventure project", "*.c64adv")])
        if p:
            self.app.project.export_file(p)
            self.app.update_title()
            self.app.say("project file written: " + p, GREEN)

    def do_build(self):
        self.app.show(BuildScreen)

    def do_play(self):
        BuildScreen.quick_play(self.app)

    def do_quit(self):
        self.app.quit_app()


class ScriptText(tk.Text):
    """A script box that colours the script as it is typed and checks it a moment after each
    change: the first mistake's line is marked in red and told in the label `msg`.
    check(text) -> (line, message) or None."""

    def __init__(self, parent, check, msg=None, **kw):
        kw.setdefault("bg", "#000040")
        kw.setdefault("fg", FG)
        kw.setdefault("insertbackground", HI)
        kw.setdefault("font", FONT_S)
        kw.setdefault("undo", True)
        super().__init__(parent, **kw)
        self.check, self.msg, self._job = check, msg, None
        for tag, col in (("kw", HI), ("str", GREEN), ("sub", "#ff9f4a"), ("num", CYAN), ("cmt", GREY)):
            self.tag_configure(tag, foreground=col)
        self.tag_configure("err", background="#7a1010")
        self.bind("<KeyRelease>", self._changed)
        self.bind("<<Paste>>", self._changed)

    def _changed(self, _e=None):
        if self._job:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        self._job = self.after(450, self.refresh)

    def set(self, text):
        self.delete("1.0", "end")
        self.insert("1.0", text)
        self.edit_reset() if hasattr(self, "edit_reset") else None
        self.refresh()

    def refresh(self):
        self._job = None
        from advstudio import script as S
        text = self.get("1.0", "end-1c")
        for t in ("kw", "str", "num", "cmt", "err"):
            self.tag_remove(t, "1.0", "end")
        for tag, ln, a, b in S.spans(text):
            self.tag_add(tag, "%d.%d" % (ln, a), "%d.%d" % (ln, b))
        try:
            p = self.check(text) if text.strip() else None
        except Exception as ex:                       # (a checker failure isn't the writer's mistake)
            p = None
        self.problem = p
        if p:
            self.tag_add("err", "%d.0" % p[0], "%d.end" % p[0])
            if self.msg is not None:
                self.msg.config(text="LINE %d: %s" % p, fg=RED)
        elif self.msg is not None:
            self.msg.config(text="", fg=GREY)
        return p


class Screen(tk.Frame):
    title = ""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.pr = app.project
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x")
        label(hdr, self.title.upper(), fg=HI, font=FONT_T).pack(side="left", padx=4)
        button(hdr, "< Menu (Esc)", lambda: app.show(MainMenu), fg=CYAN).pack(side="right", padx=4)
        button(hdr, "Save", app.save, fg=GREEN).pack(side="right", padx=4)

    def commit(self):
        """Copy what is in the fields into the project (called before saving)."""

    def leave(self):
        self.commit()
        return True


# ============================================================================= settings & party
class SettingsScreen(Screen):
    title = "Adventure settings & party"
    PCF = [("name", "Name", 12), ("class", "Class", None), ("level", "Level", 4), ("hp", "Hit points", 4),
           ("str", "Strength", 4), ("dex", "Dexterity", 4), ("con", "Constitution", 4),
           ("int", "Intelligence", 4), ("cha", "Charisma", 4), ("weapon", "Weapon", None), ("armour", "Armour", None), ("shield", "Shield", None),
           ("icon", "Combat icon", None), ("move", "Moves", 4), ("spellbook", "Spellbook", None)]

    def __init__(self, parent, app):
        super().__init__(parent, app)
        d = self.pr.doc
        top = boxed(self, "Adventure")
        top.pack(fill="x", pady=4)
        r = tk.Frame(top, bg=BG)
        r.pack(anchor="w", padx=6, pady=4)
        self.v = {k: tk.StringVar(value=str(val)) for k, val in (
            ("title", d.get("title", "")), ("author", d.get("author", "")), ("money", MONEY.fmt(d.get("money_d", 0))),
            ("smap", d["start"].get("map", "")), ("sx", d["start"].get("x", 1)), ("sy", d["start"].get("y", 1)),
            ("sface", d["start"].get("facing", "N")), ("stav", d["start"].get("tavern", "")))}
        for i, (k, t) in enumerate((("title", "Title"), ("author", "Author"),
                                         ("money", "Starting money (£ s d)"))):
            label(r, t, font=FONT_S).grid(row=i, column=0, sticky="w")
            entry(r, self.v[k], 40 if k != "money" else 14).grid(row=i, column=1, sticky="w", padx=4, pady=1)
        label(r, "SHARED AMONG THE PARTY AS COINS.  £1 = 20S, 1S = 12D", fg=GREY, font=FONT_S).grid(
            row=2, column=2, sticky="w", padx=4)
        r2 = tk.Frame(top, bg=BG)
        r2.pack(anchor="w", padx=6, pady=4)
        label(r2, "The game starts on map", font=FONT_S).pack(side="left")
        combo(r2, self.pr.map_names(), self.v["smap"], 18).pack(side="left", padx=4)
        label(r2, "X", font=FONT_S).pack(side="left")
        entry(r2, self.v["sx"], 3).pack(side="left", padx=2)
        label(r2, "Y", font=FONT_S).pack(side="left")
        entry(r2, self.v["sy"], 3).pack(side="left", padx=2)
        label(r2, "facing", font=FONT_S).pack(side="left")
        combo(r2, P.FACINGS, self.v["sface"], 3).pack(side="left", padx=2)
        r2b = tk.Frame(top, bg=BG)
        r2b.pack(anchor="w", padx=6, pady=2)
        label(r2b, "A new game starts in the tavern", font=FONT_S).pack(side="left")
        entry(r2b, self.v["stav"], 18).pack(side="left", padx=4)
        self.v["stpic"] = tk.StringVar(value=d["start"].get("tavern_picture") or "(none)")
        label(r2b, "picture", font=FONT_S).pack(side="left")
        combo(r2b, ["(none)"] + self.pr.list_art("pictures"), self.v["stpic"], 12).pack(side="left", padx=2)
        label(r2b, "(ROLL UP CHARACTERS, OR KEEP THE PARTY BELOW; EMPTY: STRAIGHT TO THE MAP)",
              fg=GREY, font=FONT_S).pack(side="left")
        r2c = tk.Frame(top, bg=BG)
        r2c.pack(anchor="w", padx=6, pady=2)
        self.v["wtav"] = tk.StringVar(value=d.get("win_tavern", "Heroes Rest"))
        label(r2c, "Winning the game leaves the party in", font=FONT_S).pack(side="left")
        entry(r2c, self.v["wtav"], 18).pack(side="left", padx=4)
        label(r2c, "(A TRANSFER TAVERN: THEY CAN GO ON TO ANOTHER ADVENTURE; EMPTY: NOWHERE)",
              fg=GREY, font=FONT_S).pack(side="left")
        r3 = tk.Frame(top, bg=BG)
        r3.pack(anchor="w", padx=6, pady=4)
        cbt = d.get("combat", {})
        self.v["tpic"] = tk.StringVar(value=d.get("title_picture", "title") or "(none)")
        self.v["cfloor"] = tk.StringVar(value=cbt.get("floor", "floor"))
        self.v["cobst"] = tk.StringVar(value=cbt.get("obstacle", "rock") or "(none)")
        icons = self.pr.list_art("icons")
        for t, k, ch in (("Title picture", "tpic", ["(none)"] + self.pr.list_art("pictures")),
                         ("Combat floor (maps' default)", "cfloor", icons),
                         ("Combat obstacles (default)", "cobst", ["(none)"] + icons)):
            label(r3, t, font=FONT_S).pack(side="left", padx=(0, 2))
            combo(r3, ch, self.v[k], 12).pack(side="left", padx=(0, 10))
        # the boot splash: PRD Labs' by default, one of the adventure's own, or none
        sp = d.get("splash", {}) or {}
        self.v["splash"] = tk.StringVar(value=sp.get("art") or SPLASH_DEFAULT)
        self.v["splashs"] = tk.StringVar(value=str(sp.get("seconds", 3)))
        r3b = tk.Frame(top, bg=BG)
        r3b.pack(anchor="w", padx=6, pady=2)
        label(r3b, "Boot splash", font=FONT_S).pack(side="left", padx=(0, 2))
        combo(r3b, [SPLASH_DEFAULT, "(none)"] + self.pr.list_art("splash"), self.v["splash"], 18).pack(
            side="left", padx=(0, 10))
        label(r3b, "at least (seconds)", font=FONT_S).pack(side="left", padx=(0, 2))
        entry(r3b, self.v["splashs"], 3).pack(side="left", padx=(0, 10))
        label(r3b, "SHOWN WHILE THE GAME LOADS; A KEY SKIPS IT. DRAW YOUR OWN IN DRAW ART > SPLASH.",
              fg=GREY, font=FONT_S).pack(side="left")
        # the game screen's colours: the frame and its lines; headings and the key lines
        cl = d.get("colours", {}) or {}
        r3c = tk.Frame(top, bg=BG)
        r3c.pack(anchor="w", padx=6, pady=2)
        for t, k in (("Frame colour", "frame"), ("Headings colour", "heading")):
            self.v["col_" + k] = tk.StringVar(value=cl.get(k, "cyan"))
            label(r3c, t, font=FONT_S).pack(side="left", padx=(0, 2))
            combo(r3c, G.NAMES[1:8], self.v["col_" + k], 11).pack(side="left", padx=(0, 10))
        self.v["drverr"] = tk.StringVar(value="clear it" if d.get("clear_drive_errors", True) else "leave it")
        label(r3c, "Drive light after a missing file", font=FONT_S).pack(side="left", padx=(0, 2))
        combo(r3c, ["clear it", "leave it"], self.v["drverr"], 8).pack(side="left", padx=(0, 10))
        label(r3c, "THE BORDER ROUND THE VIEW AND TEXT; NAME/AC/HP AND THE KEY LINES.  (THE SCREEN'S\n"
              "MULTICOLOUR TEXT CAN ONLY BE IN THE FIRST 8 COLOURS.)", fg=GREY, font=FONT_S).pack(side="left")
        r4 = tk.Frame(top, bg=BG)
        r4.pack(anchor="w", padx=6, pady=4)
        tm = d.get("time", {})
        self.v["hunger"] = tk.StringVar(value="yes" if d.get("hunger", True) else "no")
        self.v["hour"] = tk.StringVar(value=str(tm.get("start_hour", 8)))
        self.v["tdun"] = tk.StringVar(value=str(tm.get("dungeon", 1)))
        self.v["tover"] = tk.StringVar(value=str(tm.get("overworld", 60)))
        label(r4, "Hunger", font=FONT_S).pack(side="left", padx=(0, 2))
        combo(r4, ["yes", "no"], self.v["hunger"], 4).pack(side="left", padx=(0, 10))
        self.v["scribe"] = tk.StringVar(value=str(d.get("scribe_chance", 75)))
        mo = d.get("money_opts", {})
        self.v["coinlb"] = tk.StringVar(value=str(mo.get("coin_lb", 1)))
        self.v["bankfee"] = tk.StringVar(value=str(mo.get("bank_fee", 2)))
        r5 = tk.Frame(top, bg=BG)
        r5.pack(anchor="w", padx=6, pady=2)
        for t, k in (("£1 of coins weighs (lb)", "coinlb"), ("Bank fee (pence a pound)", "bankfee")):
            label(r5, t, font=FONT_S).pack(side="left", padx=(0, 2))
            entry(r5, self.v[k], 5).pack(side="left", padx=(0, 10))
        label(r5, "SHILLINGS AND PENCE WEIGH THEIR SHARE OF IT; NOTES WEIGH NOTHING", fg=GREY,
              font=FONT_S).pack(side="left")
        # the party's reputation: 10 levels, by name
        from advstudio.script import REP_NAMES
        rp = d.get("reputation", {}) or {}
        self.v["repon"] = tk.StringVar(value="yes" if rp.get("on", True) else "no")
        rnames = [(x or "").strip() or dflt for x, dflt in zip((rp.get("names") or []) + [""] * 10, REP_NAMES)]
        self.v["repstart"] = tk.StringVar(value=rnames[max(1, min(10, int(rp.get("start", 5)))) - 1])
        self.repn = [tk.StringVar(value=x) for x in rnames]
        r7 = tk.Frame(top, bg=BG)
        r7.pack(anchor="w", padx=6, pady=2)
        label(r7, "Reputation", font=FONT_S).pack(side="left", padx=(0, 2))
        combo(r7, ["yes", "no"], self.v["repon"], 4).pack(side="left", padx=(0, 10))
        label(r7, "starts at", font=FONT_S).pack(side="left", padx=(0, 2))
        self.repstart = combo(r7, rnames, self.v["repstart"], 12)
        self.repstart.pack(side="left", padx=(0, 10))
        label(r7, "A FORGED NOTE SPOTTED LOWERS IT; SCRIPTS:  reputation up 1 / down 1,  if reputation >= NAME",
              fg=GREY, font=FONT_S).pack(side="left")
        r8 = tk.Frame(top, bg=BG)
        r8.pack(anchor="w", padx=6, pady=2)
        label(r8, "Levels 1-10", font=FONT_S).pack(side="left", padx=(0, 2))
        for i, v in enumerate(self.repn):
            e = entry(r8, v, 9)
            e.pack(side="left", padx=1)
            e.bind("<FocusOut>", lambda ev: self.repstart.config(values=[x.get() for x in self.repn]))
        tv = d.get("tavern", {})
        self.v["tvmethod"] = tk.StringVar(value={"3d6": "3d6 in order", "points": "point-buy"}.get(
            tv.get("method", "4d6"), "4d6 drop the lowest"))
        self.v["tvpoints"] = tk.StringVar(value=str(tv.get("points", 20)))
        self.v["tvmoney"] = tk.StringVar(value=MONEY.fmt(tv.get("money_d", 240)))
        self.v["tvmove"] = tk.StringVar(value=str(tv.get("move", 3)))
        self.v["tvlevel"] = tk.StringVar(value=str(tv.get("start_level", 1)))
        r6 = tk.Frame(top, bg=BG)
        r6.pack(anchor="w", padx=6, pady=2)
        label(r6, "Taverns - new characters: rolled", font=FONT_S).pack(side="left", padx=(0, 2))
        combo(r6, ["4d6 drop the lowest", "3d6 in order", "point-buy"], self.v["tvmethod"], 18).pack(side="left", padx=(0, 10))
        for t, k, w in (("points (point-buy)", "tvpoints", 4), ("start with (£ s d)", "tvmoney", 10), ("moves", "tvmove", 3),
                        ("may start at level", "tvlevel", 4)):
            label(r6, t, font=FONT_S).pack(side="left", padx=(0, 2))
            entry(r6, self.v[k], w).pack(side="left", padx=(0, 10))
        for t, k in (("Starting hour (0-23)", "hour"), ("Minutes a step: dungeon / town", "tdun"),
                     ("overworld", "tover"), ("Scribing %", "scribe")):
            label(r4, t, font=FONT_S).pack(side="left", padx=(0, 2))
            entry(r4, self.v[k], 4).pack(side="left", padx=(0, 10))
        mid = tk.Frame(self, bg=BG)
        mid.pack(fill="both", expand=True)
        pb = boxed(mid, "Party (up to 6 characters)")
        pb.pack(side="left", fill="y", padx=(0, 6))
        self.lb = listbox(pb, width=20, height=8)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        rb = tk.Frame(pb, bg=BG)
        rb.pack()
        button(rb, "Add", self.add).pack(side="left", padx=2)
        button(rb, "Remove", self.remove).pack(side="left", padx=2)
        cb = boxed(mid, "Character")
        cb.pack(side="left", fill="both", expand=True)
        self.cv = {}
        items = [""] + [it["name"] for it in self.pr.items]
        choices = {"class": P.CLASSES, "weapon": items, "armour": items, "shield": items,
                   "icon": self.pr.list_art("icons"),
                   "spellbook": [""] + [it["name"] for it in self.pr.items if it.get("type") == "book"]}
        for i, (k, t, w) in enumerate(self.PCF):
            label(cb, t, font=FONT_S).grid(row=i, column=0, sticky="w", padx=6)
            v = tk.StringVar()
            self.cv[k] = v
            (combo(cb, choices[k], v, 18) if k in choices else entry(cb, v, w)).grid(row=i, column=1, sticky="w", pady=1)
        packb = boxed(mid, "Items the party starts with")
        packb.pack(side="left", fill="y", padx=6)
        self.pack_lb = listbox(packb, width=18, height=8)
        self.pack_lb.pack(padx=6, pady=4)
        self.pack_item = tk.StringVar()
        combo(packb, items[1:], self.pack_item, 16).pack(padx=6)
        rr = tk.Frame(packb, bg=BG)
        rr.pack(pady=4)
        button(rr, "Add", self.pack_add).pack(side="left", padx=2)
        button(rr, "Remove", self.pack_remove).pack(side="left", padx=2)
        self.cur = None
        self.fill()

    def fill(self):
        self.lb.delete(0, "end")
        if getattr(self.lb, "sel_state", None): self.lb.sel_state["last"] = None
        for c in self.pr.doc["party"]:
            self.lb.insert("end", "%-10s %s" % (c["name"], c.get("class", "")))
        self.pack_lb.delete(0, "end")
        for n in self.pr.doc.get("pack", []):
            self.pack_lb.insert("end", n)

    def pick(self):
        self.commit_char()
        sel = self.lb.curselection()
        if not sel:
            return
        self.cur = sel[0]
        c = self.pr.doc["party"][self.cur]
        for k, v in self.cv.items():
            v.set(str(c.get(k, "")))

    def commit_char(self):
        if self.cur is None or self.cur >= len(self.pr.doc["party"]):
            return
        c = self.pr.doc["party"][self.cur]
        for k, v in self.cv.items():
            val = v.get().strip()
            if k in ("level", "hp", "str", "dex", "con", "int", "cha", "move"):
                try:
                    val = int(val or 0)
                except ValueError:
                    continue
            if k == "name":
                val = val.upper()[:10]
            if c.get(k) != val:
                c[k] = val
                self.app.changed()

    def commit(self):
        self.commit_char()
        d = self.pr.doc
        new = {"title": self.v["title"].get().upper(), "author": self.v["author"].get()}
        try:
            new["money_d"] = MONEY.parse(self.v["money"].get() or "0")
        except ValueError:
            self.app.say("write the starting money like  £2 10s  or  15s 6d", RED)
            return
        try:
            start = {"map": self.v["smap"].get(), "x": int(self.v["sx"].get()), "y": int(self.v["sy"].get()),
                     "facing": self.v["sface"].get() or "N"}
            if self.v["stav"].get().strip():
                start["tavern"] = self.v["stav"].get().strip()
                if self.v["stpic"].get() not in ("", "(none)"):
                    start["tavern_picture"] = self.v["stpic"].get()
        except ValueError:
            self.app.say("numbers only in X / Y", RED)
            return
        new["start"] = start
        try:
            new["time"] = {"start_hour": max(0, min(23, int(self.v["hour"].get() or 8))),
                           "dungeon": max(0, min(255, int(self.v["tdun"].get() or 0))),
                           "overworld": max(0, min(255, int(self.v["tover"].get() or 0)))}
        except ValueError:
            self.app.say("numbers only in the starting hour and minutes a step", RED)
            return
        new["hunger"] = self.v["hunger"].get() != "no"
        try:
            new["tavern"] = {"method": {"3d6 in order": "3d6", "point-buy": "points"}.get(self.v["tvmethod"].get(), "4d6"),
                             "points": max(0, min(60, int(self.v["tvpoints"].get() or 20))),
                             "money_d": MONEY.parse(self.v["tvmoney"].get() or "0"),
                             "move": max(1, min(12, int(self.v["tvmove"].get() or 3))),
                             "start_level": max(1, min(255, int(self.v["tvlevel"].get() or 1)))}
        except ValueError:
            self.app.say("taverns: numbers for points and moves, money like £1 10s", RED)
            return
        try:
            new["money_opts"] = {"coin_lb": max(0.25, min(60.0, float(self.v["coinlb"].get() or 1))),
                                 "bank_fee": max(0, min(255, int(self.v["bankfee"].get() or 0)))}
        except ValueError:
            self.app.say("numbers only in the coin weight and the bank fee", RED)
            return
        try:
            new["scribe_chance"] = max(0, min(100, int(self.v["scribe"].get() or 75)))
        except ValueError:
            self.app.say("the scribing chance is a number (percent)", RED)
            return
        names = [" ".join(v.get().split())[:16] for v in self.repn]
        if any(not x for x in names) or len({x.lower() for x in names}) < 10:
            self.app.say("reputation: ten different names, one for each level", RED)
            return
        st = self.v["repstart"].get().strip().lower()
        start = next((i for i, x in enumerate(names, 1) if x.lower() == st), 5)
        new["reputation"] = {"on": self.v["repon"].get() != "no", "start": start, "names": names}
        none = lambda x: "" if x == "(none)" else x
        new["title_picture"] = none(self.v["tpic"].get())
        try:
            secs = max(0, min(20, int(self.v["splashs"].get())))
        except ValueError:
            self.app.say("the splash's seconds: a number, 0 to 20", RED)
            return
        art = self.v["splash"].get()
        new["splash"] = {"art": "" if art == SPLASH_DEFAULT else art, "seconds": secs}
        new["combat"] = {"floor": self.v["cfloor"].get(), "obstacle": none(self.v["cobst"].get())}
        new["clear_drive_errors"] = self.v["drverr"].get() != "leave it"
        new["win_tavern"] = self.v["wtav"].get().strip()
        new["colours"] = {k: (self.v["col_" + k].get() if self.v["col_" + k].get() in G.NAMES[1:8] else "cyan")
                          for k in ("frame", "heading")}
        for k, v in new.items():
            if d.get(k) != v:
                d[k] = v
                self.app.changed()

    def add(self):
        if len(self.pr.doc["party"]) >= 6:
            self.app.say("a party has at most 6 characters", RED)
            return
        self.commit_char()
        self.pr.doc["party"].append({"name": "HERO", "class": "fighter", "level": 1, "hp": 8, "str": 12, "dex": 12,
                                     "con": 12, "int": 10, "cha": 10, "weapon": "", "armour": "", "shield": "", "icon": "fighter", "move": 3})
        self.app.changed()
        self.fill()

    def remove(self):
        sel = self.lb.curselection()
        if sel and len(self.pr.doc["party"]) > 1:
            del self.pr.doc["party"][sel[0]]
            self.cur = None
            self.app.changed()
            self.fill()

    def pack_add(self):
        n = self.pack_item.get()
        if n:
            self.pr.doc.setdefault("pack", []).append(n)
            self.app.changed()
            self.fill()

    def pack_remove(self):
        sel = self.pack_lb.curselection()
        if sel:
            del self.pr.doc["pack"][sel[0]]
            self.app.changed()
            self.fill()


# ============================================================================= record editors
class RecordScreen(Screen):
    """A list of records with a form (monsters, items)."""
    FIELDS = []
    KIND = ""

    def __init__(self, parent, app):
        super().__init__(parent, app)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        lb = boxed(body, self.KIND + "s")
        lb.pack(side="left", fill="y")
        self.lb = listbox(lb, width=22, height=24)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        r = tk.Frame(lb, bg=BG)
        r.pack(pady=4)
        button(r, "New", self.new).pack(side="left", padx=2)
        button(r, "Copy", self.copy).pack(side="left", padx=2)
        button(r, "Delete", self.delete).pack(side="left", padx=2)
        self.listframe = lb
        self.form = boxed(body, self.KIND)
        self.form.pack(side="left", fill="both", expand=True, padx=6)
        self.v = {}
        self.rows = {}
        for i, (k, t, kind, extra) in enumerate(self.FIELDS):
            lw = label(self.form, t, font=FONT_S)
            lw.grid(row=i, column=0, sticky="w", padx=6, pady=2)
            v = tk.StringVar()
            self.v[k] = v
            if kind == "choice":
                w = combo(self.form, extra() if callable(extra) else extra, v, 18)
            else:
                w = entry(self.form, v, extra or 20)
            w.grid(row=i, column=1, sticky="w")
            self.rows[k] = (lw, w)
        self.help = label(self.form, self.HELP, fg=GREY, font=FONT_S, justify="left")
        self.help.grid(row=len(self.FIELDS), column=0, columnspan=3, sticky="w", padx=6, pady=8)
        self.preview = tk.Canvas(self.form, width=64, height=64, bg="black", highlightthickness=0)
        self.preview.grid(row=0, column=2, rowspan=4, padx=12)
        self.cur = None
        self.fill()

    def records(self):
        return []

    def fill(self, keep=None):
        self.lb.delete(0, "end")
        if getattr(self.lb, "sel_state", None): self.lb.sel_state["last"] = None
        for r in self.records():
            self.lb.insert("end", r["name"])
        if keep is not None and keep < len(self.records()):
            self.lb.selection_set(keep)
            self.pick()

    def pick(self):
        self.commit()
        sel = self.lb.curselection()
        if not sel:
            return
        self.cur = sel[0]
        rec = self.records()[self.cur]
        for k, t, kind, extra in self.FIELDS:
            if kind == "money":
                v = rec.get(k, 0)
                if k == "loot_d" and k not in rec:          # (an older monster: shillings)
                    v = min(255, int(rec.get("gold", 0) or 0) * 12)
                self.v[k].set(MONEY.fmt(v))
            elif kind == "tnotes":
                self.v[k].set(MONEY.fmt_notes(rec.get(k)))
            elif kind == "till":
                self.v[k].set(MONEY.fmt_coins(rec["cash_coins"]) if rec.get("cash_coins")
                              else MONEY.fmt(rec.get(k, 0)))
            else:
                self.v[k].set(str(rec.get(k, "")))
        self.show_preview(rec)

    def show_preview(self, rec):
        pass

    def commit(self):
        if self.cur is None or self.cur >= len(self.records()):
            return
        rec = self.records()[self.cur]
        for k, t, kind, extra in self.FIELDS:
            val = self.v[k].get().strip()
            if kind == "int":
                try:
                    val = int(val or 0)
                except ValueError:
                    self.app.say("%s must be a number" % t, RED)
                    continue
            if kind == "money":
                try:
                    val = MONEY.parse(val)
                except ValueError:
                    self.app.say("%s: write money like  £2 5s 6d,  15s  or  6d" % t, RED)
                    continue
                if val > 65535:
                    self.app.say("%s: at most £273 1s 3d" % t, RED)
                    continue
            if kind == "tnotes":                    # the till's notes; empty: the usual
                try:
                    n = MONEY.parse_notes(val)
                except ValueError as ex:
                    self.app.say("%s: %s" % (t, ex), RED)
                    continue
                if rec.get(k) != n:
                    if n is None:
                        rec.pop(k, None)
                    else:
                        rec[k] = n
                    self.app.changed()
                if n and any(n) and str(rec.get("notes", True)).lower() in ("no", "false", "0"):
                    self.app.say("%s: this shop doesn't take notes, so it holds none" % rec.get("name", "shop"), RED)
                continue
            if kind == "till":                      # coins as written (300d), or pounds split the usual way
                try:
                    tot = MONEY.parse(val or "0")
                except ValueError:
                    self.app.say("%s: write money like  £2,  £1 10s 60d  or  300d" % t, RED)
                    continue
                c = MONEY.written_coins(val)
                if c and max(c) > 65535:
                    self.app.say("%s: at most 65535 of each coin" % t, RED)
                    continue
                c = list(c) if c else None
                if rec.get("cash_coins") != c or rec.get(k) != tot:
                    if c:
                        rec["cash_coins"] = c
                    else:
                        rec.pop("cash_coins", None)
                    rec[k] = tot
                    self.app.changed()
                continue
            if kind == "weight":
                if val == "":
                    if k in rec:
                        del rec[k]
                        self.app.changed()
                    continue
                try:
                    val = max(0, min(255, int(round(float(val)))))
                except ValueError:
                    self.app.say("%s is a number of pounds (lb), or empty for the usual weight" % t, RED)
                    continue
            if kind == "dice" and val and not re.match(r"^\d+d\d+(\+\d+)?$", val.replace(" ", "")):
                self.app.say("%s looks like 1d6 or 2d4+1" % t, RED)
                continue
            if rec.get(k) != val:
                old = rec.get(k)
                rec[k] = val
                self.app.changed()
                if k == "name" and old:
                    self.renamed(old, val)
                    i = self.cur                      # show the new name in the list
                    sel = self.lb.curselection()
                    self.lb.delete(i)
                    self.lb.insert(i, val)
                    if sel:
                        self.lb.selection_set(sel[0])

    def renamed(self, old, new):
        pass

    def new(self):
        self.commit()
        recs = self.records()
        rec = dict(self.DEFAULT, name="New %s %d" % (self.KIND.lower(), len(recs) + 1))
        if "cash_d" in rec:                          # a new shop's till: the adventure's price list
            rec["cash_d"] = int(self.pr.doc.get("shop_till_d", rec["cash_d"]))
        recs.append(rec)
        self.app.changed()
        self.cur = None
        self.fill(len(recs) - 1)

    def copy(self):
        if self.cur is None:
            return
        self.commit()
        recs = self.records()
        r = dict(recs[self.cur])
        r["name"] = r["name"] + " copy"
        recs.append(r)
        self.app.changed()
        self.cur = None
        self.fill(len(recs) - 1)

    def delete(self):
        if self.cur is None:
            return
        name = self.records()[self.cur]["name"]
        if not messagebox.askyesno(APP, "Delete %s?" % name):
            return
        del self.records()[self.cur]
        self.cur = None
        self.app.changed()
        self.fill()


class MonsterScreen(RecordScreen):
    title = "Monsters"
    KIND = "Monster"
    HELP = ("HARDINESS: D8 ROLLS OF HIT POINTS.  ARMOUR CLASS: 10 = NONE, LOWER IS BETTER.\n"
            "TO HIT: THE D20 ROLL IT NEEDS AGAINST ARMOUR CLASS 0 (LOWER IS DEADLIER).  DAMAGE: 1D6, 2D4+1 ...\n"
            "MOVES: SQUARES PER COMBAT TURN.  NAME IT IN A SCRIPT:  fight 3 Orc")
    DEFAULT = {"hd": 1, "ac": 7, "to_hit": 19, "attacks": 1, "damage": "1d6", "move": 3, "icon": "orc", "xp": 10, "loot_d": 0}

    def __init__(self, parent, app):
        self.FIELDS = [("name", "Name", "text", 16), ("hd", "Hardiness (d8s of hit points)", "int", 4), ("ac", "Armour class", "int", 4),
                       ("to_hit", "To hit (d20 roll vs AC 0)", "int", 4), ("attacks", "Attacks per turn", "int", 4),
                       ("damage", "Damage", "dice", 8), ("move", "Moves", "int", 4),
                       ("icon", "Combat icon", "choice", lambda: app.project.list_art("icons")),
                       ("xp", "Experience", "int", 6), ("loot_d", "Money carried (£ s d, up to 21s 3d)", "money", 10),
                       ("range", "Shoots: range in squares (0 no)", "int", 4), ("shot", "Shot damage", "dice", 8),
                       ("shots", "Shots in a fight (0 no end)", "int", 4)]
        super().__init__(parent, app)

    def records(self):
        return self.pr.monsters

    def show_preview(self, rec):
        rel = "art/icons/%s.png" % rec.get("icon", "")
        self.preview.delete("all")
        try:
            im = self.pr.image(rel).resize((64, 64), Image.NEAREST)
        except Exception:
            return
        self._ph = ImageTk.PhotoImage(im)
        self.preview.create_image(0, 0, image=self._ph, anchor="nw")


class ItemScreen(RecordScreen):
    title = "Items"
    KIND = "Item"
    HELP = ("WEAPONS: DAMAGE AND TO-HIT BONUS.  ARMOUR AND SHIELDS: HOW MUCH THEY LOWER\n"
            "THE ARMOUR CLASS.  CLASSES: F P M T (FIGHTER PRIEST MAGE THIEF) WHO CAN USE IT.\n"
            "A FOUND WEAPON OR ARMOUR IS WORN AT ONCE BY SOMEONE WHO HAS NONE.\n"
            "HIDDEN: NEVER SHOWN AND TAKES NO ROOM IN THE PACK - A CURSE, A BLESSING, A SECRET\n"
            "THE STORY KEEPS.  ITS TO-HIT AND ARMOUR BONUS (MAY BE BELOW 0) COUNT FOR THE WHOLE\n"
            "PARTY WHILE IT HAS IT.  NOTHING IS SAID WHEN ITEMS COME OR GO: SAY IT IF YOU WANT.\n"
            "IN A SCRIPT:  give item Curse  /  take item Curse  /  if has Curse ... else ... end\n"
            "VALUE: WHAT SHOPS ASK FOR IT (£1 = 20S, 1S = 12D).  WEIGHT IN LB, EMPTY FOR THE USUAL\n"
            "(WEAPON 5, ARMOUR 30, SHIELD 10, THING 1).  A CHARACTER CARRIES 10 LB PER POINT OF STRENGTH;\n"
            "OVER A THIRD OF THAT SLOWS THEM IN COMBAT.  COINS WEIGH TOO: 48 PENNIES, 80 SHILLINGS OR\n"
            "60 SOVEREIGNS TO THE LB.\n"
            "FOOD: MEALS IN IT.  WHEN THE PARTY RESTS EACH CHARACTER EATS A MEAL FROM THEIR PACK\n"
            "(OR A FRIEND'S).  A DAY WITHOUT FOOD: ONE LEVEL HUNGRIER (3 AT MOST, NEVER DEADLY); A REST\n"
            "WITH A MEAL: ONE LEVEL LESS.  THE HUNGRY DON'T HEAL OR MEMORISE SPELLS.\n"
            "BOOK: A SPELLBOOK - ITS KIND OF MAGIC AND THE SPELLS IN IT (CLICK TO TICK).  WHOEVER\n"
            "CARRIES ONE CAN MEMORISE ITS SPELLS; A SECOND BOOK IS COPIED INTO THE FIRST AND GONE.\n"
            "SCROLL: ONE SPELL, SCRIBED INTO A BOOK WITH THE CHANCE % (EMPTY: THE ADVENTURE'S).\n"
            "GIVE A BOOK TO ONE CHARACTER:  give item Arcane Book to 2\n"
            "RANGE: A WEAPON THAT SHOOTS (BOW, CROSSBOW, SLING) - IN COMBAT R AIMS AT A MONSTER THAT\n"
            "MANY SQUARES AWAY, AT MOST.  SHOOTS: ITS AMMUNITION (AN AMMO ITEM WITH SHOTS IN IT, IN THE\n"
            "SHOOTER'S PACK; EMPTY: NEEDS NONE, LIKE A SLING).  HAND TO HAND, A BOW IS ONLY A FIST (1D2).")
    DEFAULT = {"type": "thing", "damage": "", "hit": 0, "ac": 0, "value_d": 12, "classes": "FPMT"}
    FIELDS = [("name", "Name", "text", 16), ("type", "Kind", "choice", P.ITEM_TYPES),
              ("damage", "Damage (weapons)", "dice", 8), ("hit", "To-hit bonus", "int", 4),
              ("ac", "Armour bonus", "int", 4), ("value_d", "Value (£ s d)", "money", 12),
              ("weight", "Weight (lb)", "weight", 5), ("meals", "Meals (food) / shots (ammo)", "int", 4),
              ("range", "Range in squares (bows, slings)", "int", 4),
              ("classes", "Classes", "text", 6)]

    def __init__(self, parent, app):
        from advstudio import magic as MG
        self.FIELDS = ItemScreen.FIELDS + [
            ("magic", "Kind of magic (book)", "choice", lambda: [""] + [k.get("name", "") for k in MG.kinds(app.project.doc)]),
            ("spell", "Spell (scroll)", "choice", lambda: [""] + [x["name"] for x in app.project.spells]),
            ("chance", "Scribe chance % (scroll)", "text", 4),
            ("ammo", "Shoots (ammunition item)", "choice",
             lambda: [""] + [x["name"] for x in app.project.items if x.get("type") == "ammo"])]
        self.book_lb = None
        super().__init__(parent, app)
        bf = tk.Frame(self.form, bg=BG)
        bf.grid(row=0, column=3, rowspan=len(self.FIELDS), sticky="n", padx=8)
        label(bf, "SPELLS IN THE BOOK", fg=CYAN, font=FONT_S).pack(anchor="w")
        self.book_lb = listbox(bf, width=26, height=16)
        self.book_lb.pack()
        on_select(self.book_lb, self.toggle_spell)
        self.show_book()
        button(self.listframe, "Add from list", self.from_list, fg=CYAN).pack(pady=2)
        self.itemcount = label(self.listframe, "", fg=GREY, font=FONT_S)
        self.itemcount.pack()
        self.show_count()

    def show_count(self):
        n = len(self.pr.items)
        self.itemcount.config(text="%d OF 64 ITEMS" % n, fg=RED if n > 64 else HI if n > 56 else GREY)

    def fill(self, keep=None):
        super().fill(keep)
        if "itemcount" in self.__dict__:
            self.show_count()

    def from_list(self):
        """The arms, armour and gear of the old game (1300s prices) that this adventure hasn't got."""
        from advstudio import equipment as EQ
        from advstudio.money import fmt
        have = {it["name"].lower() for it in self.pr.items}
        rest = [r for r in EQ.CATALOGUE if r["name"].lower() not in have]
        if not rest:
            self.app.say("the adventure has everything on the list", GREY)
            return
        win = tk.Toplevel(self)
        win.configure(bg=BG)
        win.title("Add from the equipment list")
        label(win, "THE OLD GAME'S ARMS, ARMOUR AND GEAR AT 1300S PRICES.  PICK ANY (CTRL/SHIFT FOR MORE),\n"
                   "THEN ADD.  AN ADVENTURE HOLDS 64 ITEMS; KEEP A FEW FREE FOR CHARACTERS FROM TAVERNS.",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=8, pady=6)
        lb = tk.Listbox(win, width=70, height=24, selectmode="extended", bg=PANEL, fg=FG, font=FONT_S,
                        selectbackground=HI, selectforeground=BG)
        lb.pack(padx=8)
        for r in rest:
            what = r["type"] + (" " + r["damage"] if r["damage"] else "") + (" AC+%d" % r["ac"] if r["ac"] else "")
            lb.insert("end", "%-12s %-16s %8s  %s" % (r["name"], what, fmt(r["value_d"]), r["_note"]))

        def add():
            picked = [rest[i] for i in lb.curselection()]
            room = 64 - len(self.pr.items)
            if len(picked) > room:
                self.app.say("only %d more items fit (64 in all)" % max(0, room), RED)
                picked = picked[:max(0, room)]
            for r in picked:
                self.pr.items.append(EQ.item(r))
            if picked:
                self.app.changed()
                self.fill(len(self.pr.items) - 1)
                self.app.say("added %d items" % len(picked), GREEN)
            win.destroy()
        button(win, "Add", add, fg=GREEN).pack(pady=6)
        win.lb, win.add, win.rest = lb, add, rest           # (for tests)
        self.list_win = win

    def records(self):
        return self.pr.items

    def pick(self):
        super().pick()
        self.show_book()

    def show_book(self):
        if self.book_lb is None:
            return
        self.book_lb.delete(0, "end")
        if getattr(self.book_lb, "sel_state", None): self.book_lb.sel_state["last"] = None
        if self.cur is None or self.cur >= len(self.records()):
            return
        it = self.records()[self.cur]
        if it.get("type") != "book" and self.v["type"].get() != "book":
            self.book_lb.insert("end", "(only for books)")
            return
        have = {n.lower() for n in it.get("spells", [])}
        kind = (self.v["magic"].get() or it.get("magic") or "").lower()
        for x in self.pr.spells:
            if kind and (x.get("kind") or "").lower() != kind:
                continue
            self.book_lb.insert("end", "%s %-16s L%s" % ("[X]" if x["name"].lower() in have else "[ ]",
                                                         x["name"][:16], x.get("level", 1)))

    def toggle_spell(self):
        sel = self.book_lb.curselection()
        if not sel or self.cur is None:
            return
        line = self.book_lb.get(sel[0])
        if not line.startswith("["):
            return
        name = line[4:20].strip().lower()
        sp = next((x for x in self.pr.spells if x["name"][:16].lower() == name), None)
        if not sp:
            return
        it = self.records()[self.cur]
        lst = it.setdefault("spells", [])
        if any(n.lower() == sp["name"].lower() for n in lst):
            it["spells"] = [n for n in lst if n.lower() != sp["name"].lower()]
        else:
            lst.append(sp["name"])
        self.app.changed()
        self.show_book()
        self.book_lb.selection_set(sel[0])

    def renamed(self, old, new):
        for c in self.pr.doc.get("party", []):
            for k in ("weapon", "armour", "shield"):
                if c.get(k) == old:
                    c[k] = new
        self.pr.doc["pack"] = [new if n == old else n for n in self.pr.doc.get("pack", [])]
        for c in self.pr.doc.get("party", []):
            if c.get("spellbook") == old:
                c["spellbook"] = new
        for x in self.pr.spells:
            if x.get("item") == old:
                x["item"] = new
        for sh in self.pr.doc.get("shops", []):
            for w in sh.get("items", []):
                if w.get("item") == old:
                    w["item"] = new


class SpellScreen(RecordScreen):
    """Spells: what each does, who can cast it (its kind of magic) and when.  Only the fields that
    mean something for the spell are shown, with what it does in plain words above them."""
    title = "Spells"
    KIND = "Spell"
    HELP = ("ONLY THE FIELDS THAT MATTER FOR THIS SPELL ARE SHOWN.  NAMES: 12 LETTERS ON THE C64.\n"
            "OWN WORDS (UP TO 38 LETTERS): CAST - AFTER THE CASTER'S NAME (\"HURLS A BALL OF FIRE!\");\n"
            "ON EACH TARGET - AFTER ITS NAME (\"IS SCORCHED FOR\": THE DAMAGE FOLLOWS); RESISTED - WHEN\n"
            "A TARGET SAVES.  EMPTY: THE USUAL WORDS.  RANGE: SQUARES FROM THE CASTER (0: ANYWHERE).\n"
            "SAVE %: EACH TARGET'S CHANCE TO HALVE THE DAMAGE OR SHRUG IT OFF.  COLOUR: THE CURSOR\n"
            "OVER EACH TARGET IN COMBAT.  SCRIPT: RUNS AFTER THE SPELL, LIKE AN EVENT'S (SAY, FLAGS,\n"
            "ITEMS ...; OUT-OF-COMBAT SPELLS MAY ALSO TELEPORT, GO TO A MAP, SHOW A PICTURE).")
    DEFAULT = {"kind": "Arcane", "level": 1, "when": "combat", "effect": "damage", "target": "one enemy",
               "dice": "1d6", "amount": 1, "flag": "", "flag_action": "", "item": "", "item_action": "",
               "notes": "", "save": 0, "on_save": "half", "range": 0, "colour": "red", "cast_text": "",
               "hit_text": "", "save_text": "", "script": ""}
    NONE = "(none)"

    def __init__(self, parent, app):
        from advstudio import magic as MG
        self.MG = MG
        none = self.NONE
        self.FIELDS = [("name", "Name", "text", 16),
                       ("kind", "Kind of magic", "choice", lambda: [k.get("name", "") for k in MG.kinds(app.project.doc)]),
                       ("level", "Level (slots it takes)", "choice", ["1", "2", "3", "4", "5"]),
                       ("when", "Cast when", "choice", MG.WHEN), ("effect", "Effect", "choice", MG.EFFECTS),
                       ("target", "Target", "choice", MG.TARGETS), ("range", "Range (squares, 0 any)", "int", 4),
                       ("dice", "Dice (HP / rounds)", "text", 8), ("amount", "Better / worse by (1-7)", "int", 4),
                       ("save", "Save % (0-100)", "int", 4), ("on_save", "A save means", "choice", ["half", "none"]),
                       ("colour", "Colour in combat", "choice", MG.COLOURS),
                       ("cast_text", "Words when cast", "text", 40), ("hit_text", "Words on each target", "text", 40),
                       ("save_text", "Words when resisted", "text", 40),
                       ("flag_action", "Extra: flag", "choice", [none, "set", "clear"]), ("flag", "  flag name", "text", 16),
                       ("item_action", "Extra: item", "choice", [none, "give", "take"]),
                       ("item", "  item", "choice", lambda: [none] + [it["name"] for it in app.project.items]),
                       ("notes", "Notes (for you)", "text", 40)]
        self.summary = None
        self.script_txt = None
        super().__init__(parent, app)
        side = tk.Frame(self.form, bg=BG)
        side.grid(row=0, column=3, rowspan=len(self.FIELDS), sticky="n", padx=8)
        label(side, "WHAT IT DOES", fg=CYAN, font=FONT_S).pack(anchor="w")
        self.summary = label(side, "", fg=HI, font=FONT_S, justify="left", wraplength=330)
        self.summary.pack(anchor="w", pady=(0, 8))
        label(side, "SCRIPT (RUNS AFTER THE SPELL)", fg=CYAN, font=FONT_S).pack(anchor="w")
        self.script_msg = label(side, "", fg=GREY, font=FONT_S, justify="left", wraplength=330)
        self.script_txt = ScriptText(side, self.spell_problem, self.script_msg, width=40, height=10)
        self.script_txt.pack(anchor="w")
        rr = tk.Frame(side, bg=BG)
        rr.pack(anchor="w", pady=4)
        button(rr, "Check the script", self.check_script).pack(side="left")
        self.script_msg.pack(anchor="w")
        for k in ("when", "effect", "target", "on_save", "dice", "amount", "save", "range", "kind", "level",
                  "flag_action", "flag", "item_action", "item"):
            self.v[k].trace_add("write", lambda *a: self.refresh())
        self.refresh()

    def records(self):
        return self.pr.spells

    def renamed(self, old, new):
        for it in self.pr.items:
            if it.get("spell") == old:
                it["spell"] = new
            if old in it.get("spells", []):
                it["spells"] = [new if n == old else n for n in it["spells"]]

    def new(self):
        super().new()
        kinds = self.MG.kinds(self.pr.doc)
        if kinds and self.records():
            self.records()[-1]["kind"] = kinds[0].get("name", "")
            self.v["kind"].set(kinds[0].get("name", ""))

    def current_values(self):
        """The spell as the fields show it now (for the summary and which fields to show)."""
        d = {k: v.get() for k, v in self.v.items()}
        for k in ("flag_action", "item_action", "item"):
            if d.get(k) == self.NONE:
                d[k] = ""
        if self.script_txt is not None:
            d["script"] = self.script_txt.get("1.0", "end-1c")
        return d

    def refresh(self):
        if self.summary is None:
            return
        if self.cur is None:
            self.summary.config(text="")
            return
        d = self.current_values()
        show = self.MG.relevant(d)
        for k, (lw, w) in self.rows.items():
            if k in show:
                lw.grid()
                w.grid()
            else:
                lw.grid_remove()
                w.grid_remove()
        self.summary.config(text=self.MG.describe(d))

    def pick(self):
        super().pick()
        if self.cur is not None:
            rec = self.records()[self.cur]
            for k in ("flag_action", "item_action", "item"):
                self.v[k].set(rec.get(k) or self.NONE)
            self.v["level"].set(str(rec.get("level", 1)))
            for k, dflt in (("save", 0), ("range", 0), ("on_save", "half")):
                self.v[k].set(str(rec.get(k, dflt)))
            self.v["colour"].set(rec.get("colour") or self.MG.EFFECT_COLOUR.get(rec.get("effect"), "white"))
            if self.script_txt is not None:
                self.script_txt.set(rec.get("script", ""))
                self.script_msg.config(text="")
        self.refresh()

    def commit(self):
        if self.cur is None or self.cur >= len(self.records()):
            return
        rec = self.records()[self.cur]
        super().commit()
        for k in ("flag_action", "item_action", "item"):
            if rec.get(k) == self.NONE:
                rec[k] = ""
        for k, lo, hi in (("level", 1, 5), ("save", 0, 100), ("range", 0, 15), ("amount", 0, 7)):
            try:
                rec[k] = max(lo, min(hi, int(rec.get(k, lo) or lo)))
            except ValueError:
                rec[k] = lo
        if self.script_txt is not None:
            sc = self.script_txt.get("1.0", "end-1c")
            if rec.get("script", "") != sc:
                rec["script"] = sc
                self.app.changed()
        if len(rec.get("name", "")) > 12:
            self.app.say("%s: only the first 12 letters show on the C64" % rec["name"], HI)
        for k in ("cast_text", "hit_text", "save_text"):
            if len(rec.get(k) or "") > self.MG.TEXT_MAX:
                self.app.say("words are cut to %d letters on the C64" % self.MG.TEXT_MAX, HI)
        if rec.get("effect") in ("damage", "heal", "sleep") and not self.MG.dice(rec.get("dice", "")):
            self.app.say("the dice look like 2d4+1", RED)

    def spell_problem(self, text):
        from advstudio.build import Names
        d = self.current_values()
        d["script"] = text
        return self.MG.script_problem(d, Names(self.pr))

    def check_script(self):
        from advstudio.build import Names
        self.script_txt.refresh()
        d = self.current_values()
        p = self.MG.script_problem(d, Names(self.pr))
        if p:
            self.script_msg.config(text="LINE %d: %s" % p, fg=RED)
        else:
            self.script_msg.config(text="THE SCRIPT IS FINE.", fg=GREEN)
        return p


def event_refs(pr):
    """Every event: [(label, [map, id])]."""
    out = []
    for mn, m in pr.maps.items():
        for e in m.get("events", []):
            out.append(("%s: %s (%d,%d)" % (mn, e.get("name") or e.get("id"), e.get("x", 0), e.get("y", 0)), [mn, e.get("id")]))
    return out


class QuestScreen(Screen):
    """Quests: their stages, the events that begin each stage, events that run only at some
    stages (gates), and the journal entries that go with each stage.  All on the studio's side:
    the game only keeps a counter for each quest."""
    title = "Quests"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        from advstudio import quests as Q
        self.Q = Q
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = boxed(body, "Quests")
        left.pack(side="left", fill="y", padx=6, pady=4)
        self.qlb = listbox(left, width=24, height=12)
        self.qlb.pack(padx=6, pady=4)
        on_select(self.qlb, self.pick_quest)
        r = tk.Frame(left, bg=BG)
        r.pack()
        button(r, "New", self.new_quest).pack(side="left", padx=2)
        button(r, "Delete", self.del_quest).pack(side="left", padx=2)
        self.qname, self.qnotes = tk.StringVar(), tk.StringVar()
        label(left, "Name", font=FONT_S).pack(anchor="w", padx=6, pady=(8, 0))
        entry(left, self.qname, 24).pack(padx=6)
        label(left, "Notes (yours)", font=FONT_S).pack(anchor="w", padx=6)
        entry(left, self.qnotes, 24).pack(padx=6)
        mid = boxed(body, "Stages (in order; 0 is 'not begun')")
        mid.pack(side="left", fill="both", padx=6, pady=4)
        self.slb = listbox(mid, width=34, height=10)
        self.slb.pack(padx=6, pady=4)
        on_select(self.slb, self.pick_stage)
        r = tk.Frame(mid, bg=BG)
        r.pack()
        for t, f in (("New stage", self.new_stage), ("Up", lambda: self.move_stage(-1)),
                     ("Down", lambda: self.move_stage(1)), ("Delete", self.del_stage)):
            button(r, t, f).pack(side="left", padx=2)
        self.sname, self.snotes = tk.StringVar(), tk.StringVar()
        label(mid, "Stage name", font=FONT_S).pack(anchor="w", padx=6, pady=(8, 0))
        entry(mid, self.sname, 30).pack(padx=6, anchor="w")
        label(mid, "Notes (yours)", font=FONT_S).pack(anchor="w", padx=6)
        entry(mid, self.snotes, 34).pack(padx=6, anchor="w")
        label(mid, "BEGINS WHEN THESE EVENTS RUN (WHILE THE QUEST IS AT THE STAGE BEFORE):", fg=CYAN,
              font=FONT_S).pack(anchor="w", padx=6, pady=(8, 0))
        self.blb = listbox(mid, width=40, height=4)
        self.blb.pack(padx=6)
        r = tk.Frame(mid, bg=BG)
        r.pack(anchor="w", padx=6)
        self.evvar = tk.StringVar()
        self.evcombo = combo(r, [t for t, _ in event_refs(self.pr)], self.evvar, 32)
        self.evcombo.pack(side="left")
        button(r, "Add", self.add_begin).pack(side="left", padx=2)
        button(r, "Remove", self.del_begin).pack(side="left", padx=2)
        right = boxed(body, "Journal entries for this stage")
        right.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        self.jlb = listbox(right, width=30, height=6)
        self.jlb.pack(padx=6, pady=4)
        r = tk.Frame(right, bg=BG)
        r.pack(anchor="w", padx=6)
        self.jvar = tk.StringVar()
        self.jcombo = combo(r, self.entry_names(), self.jvar, 22)
        self.jcombo.pack(side="left")
        button(r, "Link", self.link_entry).pack(side="left", padx=2)
        r = tk.Frame(right, bg=BG)
        r.pack(anchor="w", padx=6, pady=2)
        button(r, "Unlink", self.unlink_entry).pack(side="left", padx=2)
        button(r, "New entry", self.new_entry, fg=GREEN).pack(side="left", padx=2)
        button(r, "Open in journal", self.open_entry, fg=CYAN).pack(side="left", padx=2)
        self.jtext = label(right, "", fg=GREY, font=FONT_S, justify="left", wraplength=300)
        self.jtext.pack(anchor="w", padx=6, pady=4)
        on_select(self.jlb, self.show_entry)
        g = boxed(right, "Gates: events that run only at some stages")
        g.pack(fill="x", padx=6, pady=6)
        self.glb = listbox(g, width=40, height=4)
        self.glb.pack(padx=6, pady=2)
        r = tk.Frame(g, bg=BG)
        r.pack(anchor="w", padx=6)
        self.gev, self.glo, self.ghi = tk.StringVar(), tk.StringVar(value="1"), tk.StringVar(value="1")
        combo(r, [t for t, _ in event_refs(self.pr)], self.gev, 24).pack(side="left")
        label(r, "stages", font=FONT_S).pack(side="left", padx=2)
        entry(r, self.glo, 3).pack(side="left")
        label(r, "-", font=FONT_S).pack(side="left")
        entry(r, self.ghi, 3).pack(side="left")
        r = tk.Frame(g, bg=BG)
        r.pack(anchor="w", padx=6, pady=2)
        button(r, "Add gate", self.add_gate).pack(side="left", padx=2)
        button(r, "Remove", self.del_gate).pack(side="left", padx=2)
        label(self, "IN SCRIPTS:  if quest Goblin Crown is Crown taken   /   if quest Goblin Crown >= 2   /   "
                    "set quest Goblin Crown to Asked   /   say \"READ JOURNAL ENTRY {journal the elder's plea}.\"",
              fg=GREY, font=FONT_S).pack(anchor="w", padx=8, pady=4)
        self.qi = self.si = None
        self.fill_quests()

    # ---- helpers
    def qs(self):
        return self.Q.quests(self.pr.doc)

    def q(self):
        return self.qs()[self.qi] if self.qi is not None and self.qi < len(self.qs()) else None

    def st(self):
        q = self.q()
        return q["stages"][self.si] if q and self.si is not None and self.si < len(q["stages"]) else None

    def entry_names(self):
        return [e["name"] for e in self.Q.journal(self.pr.doc)["entries"]]

    def ev_label(self, ref):
        for t, r in event_refs(self.pr):
            if r == list(ref):
                return t
        return "%s: event %s (gone)" % tuple(ref)

    def ev_ref(self, text):
        for t, r in event_refs(self.pr):
            if t == text:
                return r
        return None

    # ---- quests
    def fill_quests(self, keep=None):
        self.commit_fields()
        self.qlb.delete(0, "end")
        for q in self.qs():
            self.qlb.insert("end", "%s (%d)" % (q.get("name", "?"), len(q.get("stages", []))))
        if keep is not None and keep < len(self.qs()):
            self.qlb.selection_set(keep)
            self.qi = keep
        self.show_quest()

    def pick_quest(self):
        sel = self.qlb.curselection()
        if sel:
            self.commit_fields()
            self.qi, self.si = sel[0], None
            self.show_quest()

    def show_quest(self):
        q = self.q()
        self.qname.set(q.get("name", "") if q else "")
        self.qnotes.set(q.get("notes", "") if q else "")
        self.slb.delete(0, "end")
        self.glb.delete(0, "end")
        if q:
            for n, st in enumerate(q.get("stages", []), 1):
                self.slb.insert("end", "%d %s" % (n, st.get("name", "")))
            for gt in q.get("gates", []):
                self.glb.insert("end", "%s: stages %d-%d" % (self.ev_label(gt[:2]), gt[2], gt[3]))
        if self.si is not None and q and self.si < len(q["stages"]):
            self.slb.selection_set(self.si)
        self.show_stage()

    def new_quest(self):
        self.commit_fields()
        self.qs().append({"name": "New quest %d" % (len(self.qs()) + 1), "notes": "", "stages": [], "gates": []})
        self.app.changed()
        self.fill_quests(len(self.qs()) - 1)

    def del_quest(self):
        if self.q() is not None:
            del self.qs()[self.qi]
            self.qi = self.si = None
            self.app.changed()
            self.fill_quests()

    # ---- stages
    def pick_stage(self):
        sel = self.slb.curselection()
        if sel:
            self.commit_fields()
            self.si = sel[0]
            self.show_stage()

    def show_stage(self):
        st = self.st()
        self.sname.set(st.get("name", "") if st else "")
        self.snotes.set(st.get("notes", "") if st else "")
        self.blb.delete(0, "end")
        self.jlb.delete(0, "end")
        self.jtext.config(text="")
        if st:
            for b in st.get("begins", []):
                self.blb.insert("end", self.ev_label(b))
            nums = self.Q.numbers(self.pr.doc)
            for jn in st.get("journal", []):
                self.jlb.insert("end", "%s  (ENTRY %s)" % (jn, nums.get(jn.strip().lower(), "?")))

    def new_stage(self):
        q = self.q()
        if not q:
            return
        self.commit_fields()
        q["stages"].append({"name": "Stage %d" % (len(q["stages"]) + 1), "notes": "", "begins": [], "journal": []})
        self.si = len(q["stages"]) - 1
        self.app.changed()
        self.show_quest()

    def move_stage(self, d):
        q, i = self.q(), self.si
        if not q or i is None or not (0 <= i + d < len(q["stages"])):
            return
        self.commit_fields()
        q["stages"][i], q["stages"][i + d] = q["stages"][i + d], q["stages"][i]
        self.si = i + d
        self.app.changed()
        self.show_quest()

    def del_stage(self):
        q = self.q()
        if q and self.st() is not None:
            del q["stages"][self.si]
            self.si = None
            self.app.changed()
            self.show_quest()

    def add_begin(self):
        st, ref = self.st(), self.ev_ref(self.evvar.get())
        if st is not None and ref and ref not in [list(b) for b in st["begins"]]:
            st["begins"].append(ref)
            self.app.changed()
            self.show_stage()

    def del_begin(self):
        st, sel = self.st(), self.blb.curselection()
        if st is not None and sel:
            del st["begins"][sel[0]]
            self.app.changed()
            self.show_stage()

    # ---- journal links
    def link_entry(self):
        st, name = self.st(), self.jvar.get().strip()
        if st is not None and name and name in self.entry_names() and name not in st["journal"]:
            st["journal"].append(name)
            self.app.changed()
            self.show_stage()

    def unlink_entry(self):
        st, sel = self.st(), self.jlb.curselection()
        if st is not None and sel:
            del st["journal"][sel[0]]
            self.app.changed()
            self.show_stage()

    def new_entry(self):
        """A new journal entry for this stage, opened in the journal."""
        q, st = self.q(), self.st()
        if st is None:
            self.app.say("pick a stage first", GREY)
            return
        j = self.Q.journal(self.pr.doc)
        base = "%s: %s" % (q["name"], st.get("name", "")) if q else "entry"
        name, n = base, 2
        while name.lower() in [e["name"].lower() for e in j["entries"]]:
            name, n = "%s %d" % (base, n), n + 1
        j["entries"].append({"name": name, "text": "", "false": False, "quest": q["name"] if q else ""})
        self.Q.numbers(self.pr.doc)
        st["journal"].append(name)
        self.app.changed()
        self.app.show(JournalScreen)
        self.app.screen.select(name)

    def show_entry(self):
        st, sel = self.st(), self.jlb.curselection()
        if st is None or not sel:
            return
        name = st["journal"][sel[0]]
        for e in self.Q.journal(self.pr.doc)["entries"]:
            if e["name"].lower() == name.lower():
                t = e.get("text", "")
                self.jtext.config(text=(t[:300] + ("..." if len(t) > 300 else "")).upper())

    def open_entry(self):
        st, sel = self.st(), self.jlb.curselection()
        if st is None or not sel:
            return
        name = st["journal"][sel[0]]
        self.app.show(JournalScreen)
        self.app.screen.select(name)

    # ---- gates
    def add_gate(self):
        q, ref = self.q(), self.ev_ref(self.gev.get())
        try:
            lo, hi = int(self.glo.get()), int(self.ghi.get())
        except ValueError:
            self.app.say("gates: stages are numbers", RED)
            return
        if q and ref:
            q.setdefault("gates", []).append([ref[0], ref[1], min(lo, hi), max(lo, hi)])
            self.app.changed()
            self.show_quest()

    def del_gate(self):
        q, sel = self.q(), self.glb.curselection()
        if q and sel:
            del q["gates"][sel[0]]
            self.app.changed()
            self.show_quest()

    def commit_fields(self):
        q = self.q()
        if q is not None:
            nm = self.qname.get().strip() or q["name"]
            if (nm, self.qnotes.get()) != (q.get("name"), q.get("notes", "")):
                q["name"], q["notes"] = nm, self.qnotes.get()
                self.app.changed()
        st = self.st()
        if st is not None:
            nm = self.sname.get().strip() or st["name"]
            if (nm, self.snotes.get()) != (st.get("name"), st.get("notes", "")):
                st["name"], st["notes"] = nm, self.snotes.get()
                self.app.changed()

    def commit(self):
        self.commit_fields()


class JournalScreen(Screen):
    """The printed journal: true entries (the game sends the player to them by number) and
    false ones (lies and rumours, to be stumbled on).  Numbers are shuffled; the exporter writes
    the journal to print."""
    title = "Journal"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        from advstudio import quests as Q
        self.Q = Q
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = boxed(body, "Entries")
        left.pack(side="left", fill="y", padx=6, pady=4)
        self.lb = listbox(left, width=34, height=20)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        r = tk.Frame(left, bg=BG)
        r.pack()
        button(r, "New", self.new).pack(side="left", padx=2)
        button(r, "New false", lambda: self.new(True)).pack(side="left", padx=2)
        button(r, "Delete", self.delete).pack(side="left", padx=2)
        r = tk.Frame(left, bg=BG)
        r.pack(pady=4)
        button(r, "Add false starters", self.starters).pack(side="left", padx=2)
        button(r, "Shuffle numbers", self.shuffle).pack(side="left", padx=2)
        button(left, "Export journal (HTML, text, PDF)", self.export, fg=GREEN).pack(pady=4)
        self.count = label(left, "", fg=GREY, font=FONT_S)
        self.count.pack()
        right = boxed(body, "Entry")
        right.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        self.name, self.quest = tk.StringVar(), tk.StringVar()
        self.false = tk.BooleanVar()
        r = tk.Frame(right, bg=BG)
        r.pack(anchor="w", padx=6, pady=4)
        label(r, "Name (yours, for {journal NAME})", font=FONT_S).pack(side="left")
        entry(r, self.name, 30).pack(side="left", padx=4)
        self.num = label(r, "", fg=HI)
        self.num.pack(side="left", padx=8)
        r = tk.Frame(right, bg=BG)
        r.pack(anchor="w", padx=6)
        tk.Checkbutton(r, text="FALSE ENTRY (A LIE, A RUMOUR, A RED HERRING)", variable=self.false, bg=BG, fg=FG,
                       selectcolor=PANEL, activebackground=BG, font=FONT_S).pack(side="left")
        label(r, "  Quest", font=FONT_S).pack(side="left")
        combo(r, [""] + [q["name"] for q in Q.quests(self.pr.doc)], self.quest, 20).pack(side="left", padx=4)
        button(r, "Go to quest", self.go_quest, fg=CYAN).pack(side="left", padx=4)
        self.txt = tk.Text(right, width=70, height=16, wrap="word", bg="#000040", fg=FG, insertbackground=HI,
                           font=FONT_S, undo=True)
        self.txt.pack(fill="both", expand=True, padx=6, pady=4)
        self.where = label(right, "", fg=GREY, font=FONT_S, justify="left", wraplength=600)
        self.where.pack(anchor="w", padx=6)
        label(right, "THE GAME SAYS:  say \"READ JOURNAL ENTRY {journal NAME}.\"  -  THE BUILD PUTS IN THE NUMBER.\n"
                     "SHUFFLE NUMBERS DEALS THEM OUT AGAIN: PRINT THE JOURNAL AGAIN AFTER IT.",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=6, pady=4)
        self.cur = None
        self.fill()

    def ents(self):
        return self.Q.journal(self.pr.doc)["entries"]

    def fill(self, keep=None):
        nums = self.Q.numbers(self.pr.doc)
        self.lb.delete(0, "end")
        order = sorted(range(len(self.ents())), key=lambda i: nums[self.ents()[i]["name"].strip().lower()])
        self.order = order
        for i in order:
            e = self.ents()[i]
            self.lb.insert("end", "%3d %s%s%s" % (nums[e["name"].strip().lower()], "(FALSE) " if e.get("false") else "",
                                                  "(RUMOUR) " if e.get("rumour") else "", e["name"]))
        n_false = sum(1 for e in self.ents() if e.get("false"))
        self.count.config(text="%d ENTRIES, %d FALSE" % (len(self.ents()), n_false))
        if keep is not None and keep in order:
            self.lb.selection_set(order.index(keep))

    def select(self, name):
        for i, e in enumerate(self.ents()):
            if e["name"].lower() == name.lower():
                self.commit_entry()
                self.cur = i
                self.fill(i)
                self.show()
                return

    def pick(self):
        sel = self.lb.curselection()
        if sel:
            self.commit_entry()
            self.cur = self.order[sel[0]]
            self.show()

    def show(self):
        e = self.ents()[self.cur] if self.cur is not None and self.cur < len(self.ents()) else None
        self.name.set(e["name"] if e else "")
        self.quest.set(e.get("quest", "") if e else "")
        self.false.set(bool(e.get("false")) if e else False)
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", e.get("text", "") if e else "")
        self.num.config(text=("ENTRY %d" % self.Q.numbers(self.pr.doc)[e["name"].strip().lower()]) if e else "")
        # where it is used: stages that link it, events that send the player to it
        if e:
            k = e["name"].strip().lower()
            uses = ["%s, stage %d (%s)" % (q["name"], n, st.get("name", "")) for q in self.Q.quests(self.pr.doc)
                    for n, st in enumerate(q.get("stages", []), 1) if k in [x.lower() for x in st.get("journal", [])]]
            for mn, m in self.pr.maps.items():
                for ev in m.get("events", []):
                    if re.search(r"\{journal\s+%s\s*\}" % re.escape(k), ev.get("script", ""), re.I):
                        uses.append("event %s: %s" % (mn, ev.get("name") or ev.get("id")))
            if e.get("rumour"):
                uses.insert(0, "a tavern rumour of map %s (EDIT TAVERN RUMOURS)" % e["rumour"])
            self.where.config(text="USED BY: " + ("; ".join(uses) if uses else "NOTHING YET").upper())

    def commit_entry(self):
        if self.cur is None or self.cur >= len(self.ents()):
            return
        e = self.ents()[self.cur]
        new = {"name": self.name.get().strip() or e["name"], "text": self.txt.get("1.0", "end-1c"),
               "false": bool(self.false.get()), "quest": self.quest.get()}
        if any(e.get(k) != v for k, v in new.items()):
            old = e["name"]
            if new["name"].lower() != old.lower():                   # renamed: keep its number and links
                if new["name"].lower() in [x["name"].lower() for x in self.ents() if x is not e]:
                    self.app.say("there is already an entry called %r" % new["name"], RED)
                    new["name"] = old
                else:
                    nums = self.Q.journal(self.pr.doc)["numbers"]
                    nums[new["name"].strip().lower()] = nums.pop(old.strip().lower(), None) or 0
                    for q in self.Q.quests(self.pr.doc):
                        for st in q.get("stages", []):
                            st["journal"] = [new["name"] if x.lower() == old.lower() else x for x in st.get("journal", [])]
            e.update(new)
            self.app.changed()

    def new(self, false=False):
        self.commit_entry()
        base = "false entry" if false else "new entry"
        name, n = base, 1
        names = [e["name"].lower() for e in self.ents()]
        while name in names:
            n += 1
            name = "%s %d" % (base, n)
        self.ents().append({"name": name, "text": "", "false": false, "quest": ""})
        self.Q.numbers(self.pr.doc)
        self.app.changed()
        self.cur = len(self.ents()) - 1
        self.fill(self.cur)
        self.show()

    def delete(self):
        if self.cur is None:
            return
        del self.ents()[self.cur]
        self.cur = None
        self.Q.numbers(self.pr.doc)
        self.app.changed()
        self.fill()
        self.show()

    def starters(self):
        self.commit_entry()
        n = self.Q.add_false_starters(self.pr.doc)
        self.app.changed()
        self.fill()
        self.app.say("%d false entries added: rewrite them for your adventure" % n, GREEN)

    def shuffle(self):
        if not messagebox.askyesno(APP, "Deal every entry a new number?  A journal already printed\n"
                                        "won't match the game any more."):
            return
        self.commit_entry()
        self.Q.numbers(self.pr.doc, shuffle=True)
        self.app.changed()
        self.fill(self.cur)
        self.show()

    def export(self):
        self.commit_entry()
        base = os.path.join(self.pr.root, "journal")
        n = self.Q.export_html(self.pr.doc, base + ".html")
        self.Q.export_text(self.pr.doc, base + ".txt")
        self.Q.export_pdf(self.pr.doc, base + ".pdf")
        self.app.say("journal: %d entries written to %s.html, .txt and .pdf (each entry hidden until "
                     "clicked)" % (n, base), GREEN)

    def go_quest(self):
        qn = self.quest.get()
        self.commit_entry()
        self.app.show(QuestScreen)
        sc = self.app.screen
        for i, q in enumerate(sc.qs()):
            if q["name"] == qn:
                sc.qi = i
                sc.fill_quests(i)

    def commit(self):
        self.commit_entry()


class CheckScreen(Screen):
    """The whole adventure checked: what the build refuses (errors), what can never happen
    (warnings), and what nothing uses (notes).  Go to opens an event in the map editor."""
    title = "Check adventure"
    COL = {"error": RED, "warning": HI, "note": GREY}

    def __init__(self, parent, app):
        super().__init__(parent, app)
        f = boxed(self, "Check the adventure")
        f.pack(fill="both", expand=True, padx=6, pady=4)
        r = tk.Frame(f, bg=BG)
        r.pack(fill="x", padx=6, pady=4)
        button(r, "Check again", self.run, fg=GREEN).pack(side="left", padx=2)
        button(r, "Go to", self.go).pack(side="left", padx=2)
        self.show_notes = tk.BooleanVar(value=True)
        tk.Checkbutton(r, text="SHOW NOTES", variable=self.show_notes, command=self.fill, bg=BG, fg=FG,
                       selectcolor=PANEL, activebackground=BG, font=FONT_S).pack(side="left", padx=8)
        self.sum = label(r, "", font=FONT_S)
        self.sum.pack(side="left", padx=8)
        self.lb = listbox(f, width=110, height=24)
        self.lb.pack(fill="both", expand=True, padx=6, pady=4)
        self.lb.bind("<Double-Button-1>", lambda _e: self.go())
        label(f, "ERRORS STOP THE BUILD.  WARNINGS: THINGS THAT CAN NEVER HAPPEN.  NOTES: THINGS NOTHING USES.\n"
                 "GO TO (OR A DOUBLE CLICK) OPENS AN EVENT OR A MAP IN THE MAP EDITOR.",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=6, pady=4)
        self.found = []
        self.run()

    def run(self):
        from advstudio import checker
        self.app.say("checking the adventure ...", GREY)
        try:
            self.update_idletasks()
        except Exception:
            pass
        self.found = checker.check(self.pr)
        n = {k: sum(1 for f in self.found if f.level == k) for k in ("error", "warning", "note")}
        self.sum.config(text="%d ERRORS  %d WARNINGS  %d NOTES" % (n["error"], n["warning"], n["note"]),
                        fg=RED if n["error"] else HI if n["warning"] else GREEN)
        self.app.say("checked: %d errors, %d warnings, %d notes" % (n["error"], n["warning"], n["note"]),
                     RED if n["error"] else GREEN)
        self.fill()

    def shown(self):
        return [f for f in self.found if self.show_notes.get() or f.level != "note"]

    def fill(self):
        self.lb.delete(0, "end")
        items = self.shown()
        if not items:
            self.lb.insert("end", "NOTHING FOUND: THE ADVENTURE LOOKS SOUND.")
        for i, f in enumerate(items):
            self.lb.insert("end", "%-7s %s: %s" % (f.level.upper(), f.where, f.text))
            try:
                self.lb.itemconfig(i, fg=self.COL[f.level])
            except Exception:
                pass

    def go(self):
        sel = self.lb.curselection()
        items = self.shown()
        if not sel or sel[0] >= len(items):
            return
        f = items[sel[0]]
        if f.map:
            self.app.show(MapScreen)
            self.app.screen.goto(f.map, f.event)
        elif f.where.startswith("spell "):
            self.app.show(SpellScreen)
        elif f.where.startswith("item "):
            self.app.show(ItemScreen)
        elif f.where.startswith("monster "):
            self.app.show(MonsterScreen)
        elif f.where.startswith("shop "):
            self.app.show(ShopScreen)
        else:
            self.app.say("nothing to open for that one", GREY)


class PricesScreen(Screen):
    """All the adventure's prices in one place: items, services (named prices for scripts) and
    the money things start with.  Period prices: England in the 1300s."""
    title = "Prices"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        from advstudio import prices as PR
        self.PR = PR
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        # items
        f = boxed(body, "Items")
        f.pack(side="left", fill="both", padx=6, pady=4)
        self.ilb = listbox(f, width=44, height=18)
        self.ilb.pack(padx=6, pady=4)
        on_select(self.ilb, self.pick_item)
        r = tk.Frame(f, bg=BG)
        r.pack(fill="x", padx=6)
        self.iname = label(r, "", fg=HI, font=FONT_S)
        self.iname.pack(side="left")
        self.iprice = tk.StringVar()
        entry(r, self.iprice, 12).pack(side="left", padx=6)
        button(r, "Set", self.set_item).pack(side="left")
        self.inote = label(f, "", fg=GREY, font=FONT_S)
        self.inote.pack(anchor="w", padx=6)
        button(f, "Period prices (England, 1300s)", self.period, fg=CYAN).pack(anchor="w", padx=6, pady=6)
        # services
        g = boxed(body, "Services: named prices for scripts")
        g.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        self.slb = listbox(g, width=36, height=8)
        self.slb.pack(padx=6, pady=4, anchor="w")
        on_select(self.slb, self.pick_service)
        r = tk.Frame(g, bg=BG)
        r.pack(fill="x", padx=6)
        self.sname, self.sprice = tk.StringVar(), tk.StringVar()
        label(r, "Name", font=FONT_S).pack(side="left")
        entry(r, self.sname, 22).pack(side="left", padx=4)
        label(r, "Price", font=FONT_S).pack(side="left")
        entry(r, self.sprice, 10).pack(side="left", padx=4)
        r = tk.Frame(g, bg=BG)
        r.pack(fill="x", padx=6, pady=4)
        button(r, "Set", self.set_service).pack(side="left", padx=2)
        button(r, "New", self.new_service).pack(side="left", padx=2)
        button(r, "Delete", self.del_service).pack(side="left", padx=2)
        label(g, "IN A SCRIPT:  take money price Bed at the inn\n"
                 "AN ITEM'S PRICE TOO:  take money price of Plate Mail",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=6, pady=(2, 10))
        # starting money
        h = boxed(g, "Money to start with")
        h.pack(fill="x", padx=6, pady=6)
        d = self.pr.doc
        self.mv = {"party": tk.StringVar(value=MONEY.fmt(d.get("money_d", 0))),
                   "tavern": tk.StringVar(value=MONEY.fmt(d.get("tavern", {}).get("money_d", 240))),
                   "till": tk.StringVar(value=MONEY.fmt(d.get("shop_till_d", 480))),
                   "fee": tk.StringVar(value=str(d.get("money_opts", {}).get("bank_fee", 2)))}
        for i, (k, t) in enumerate((("party", "The party"), ("tavern", "A new character (tavern)"),
                                    ("till", "A new shop's till"), ("fee", "The bank's fee (d a pound)"))):
            label(h, t, font=FONT_S).grid(row=i, column=0, sticky="w", padx=6, pady=1)
            entry(h, self.mv[k], 12).grid(row=i, column=1, sticky="w")
        label(g, "A LABOURER EARNED 2-3D A DAY (ABOUT £2-3 A YEAR).  A BED AT AN INN: 1-2D.\n"
                 "A GAMBESON: A FEW SHILLINGS.  MAIL: A COUPLE OF POUNDS.  A KNIGHT'S PLATE: £8 AND MORE.",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=6, pady=6)
        self.icur = self.scur = None
        self.fill()

    # ---- items
    def fill(self):
        self.ilb.delete(0, "end")
        if getattr(self.ilb, "sel_state", None): self.ilb.sel_state["last"] = None
        from advstudio.shops import value_of
        for it in self.pr.items:
            self.ilb.insert("end", "%-16s %-7s %s" % (it["name"][:16], it.get("type", "")[:7], MONEY.fmt(value_of(it))))
        self.slb.delete(0, "end")
        if getattr(self.slb, "sel_state", None): self.slb.sel_state["last"] = None
        for k, v in self.PR.services(self.pr.doc).items():
            self.slb.insert("end", "%-22s %s" % (k[:22], MONEY.fmt(v)))

    def pick_item(self):
        sel = self.ilb.curselection()
        if not sel:
            return
        from advstudio.shops import value_of
        self.icur = sel[0]
        it = self.pr.items[self.icur]
        self.iname.config(text=it["name"].upper())
        self.iprice.set(MONEY.fmt(value_of(it)))
        p, note = self.PR.item_price(it["name"]), self.PR.note(it["name"])
        self.inote.config(text=("PERIOD PRICE: %s%s" % (MONEY.fmt(p), ("  (" + note.upper() + ")") if note else ""))
                          if p is not None else "")

    def set_item(self):
        if self.icur is None:
            return
        try:
            v = MONEY.parse(self.iprice.get() or "0")
        except ValueError as ex:
            self.app.say(str(ex), RED)
            return
        it = self.pr.items[self.icur]
        if it.get("value_d") != v:
            it["value_d"] = v
            it.pop("value", None)
            self.app.changed()
        keep = self.icur
        self.fill()
        self.ilb.selection_set(keep)

    def period(self):
        if not messagebox.askyesno(APP, "Give every item of a known name its 1300s price, add the period's\n"
                                        "services, and set the starting money and shop tills?"):
            return
        n = self.PR.apply(self.pr.doc, self.pr.items)
        d = self.pr.doc
        self.mv["party"].set(MONEY.fmt(d["money_d"]))
        self.mv["tavern"].set(MONEY.fmt(d["tavern"]["money_d"]))
        self.mv["till"].set(MONEY.fmt(d["shop_till_d"]))
        self.app.changed()
        self.fill()
        self.app.say("period prices: %d item prices changed" % n, GREEN)

    # ---- services
    def pick_service(self):
        sel = self.slb.curselection()
        if not sel:
            return
        k = list(self.PR.services(self.pr.doc))[sel[0]]
        self.scur = k
        self.sname.set(k)
        self.sprice.set(MONEY.fmt(self.PR.services(self.pr.doc)[k]))

    def set_service(self):
        name = self.sname.get().strip()
        if not name:
            return
        try:
            v = MONEY.parse(self.sprice.get() or "0")
        except ValueError as ex:
            self.app.say(str(ex), RED)
            return
        sv = self.PR.services(self.pr.doc)
        if self.scur and self.scur != name and self.scur in sv:      # renamed: keep its place
            self.pr.doc["prices"] = {(name if k == self.scur else k): (v if k == self.scur else x) for k, x in sv.items()}
        else:
            sv[name] = v
        self.scur = name
        self.app.changed()
        self.fill()

    def new_service(self):
        sv = self.PR.services(self.pr.doc)
        n = 1
        while "New price %d" % n in sv:
            n += 1
        sv["New price %d" % n] = 1
        self.scur = "New price %d" % n
        self.sname.set(self.scur)
        self.sprice.set("1d")
        self.app.changed()
        self.fill()

    def del_service(self):
        sv = self.PR.services(self.pr.doc)
        if self.scur in sv:
            del sv[self.scur]
            self.scur = None
            self.sname.set("")
            self.sprice.set("")
            self.app.changed()
            self.fill()

    def commit(self):
        d = self.pr.doc
        try:
            party = MONEY.parse(self.mv["party"].get() or "0")
            tav = MONEY.parse(self.mv["tavern"].get() or "0")
            till = MONEY.parse(self.mv["till"].get() or "0")
            fee = max(0, min(255, int(self.mv["fee"].get() or 0)))
        except ValueError:
            self.app.say("prices: money like £1 10s 6d, the fee a number of pence", RED)
            return
        changed = False
        if d.get("money_d") != party:
            d["money_d"] = party
            changed = True
        if d.setdefault("tavern", {}).get("money_d") != tav:
            d["tavern"]["money_d"] = tav
            changed = True
        if d.get("shop_till_d") != till:
            d["shop_till_d"] = till
            changed = True
        if d.setdefault("money_opts", {}).get("bank_fee", 2) != fee:
            d["money_opts"]["bank_fee"] = fee
            changed = True
        if changed:
            self.app.changed()


class StonesScreen(Screen):
    """The words on the gravestones of the graveyard plane: graves 1-20, 21-254 and 255."""
    title = "Gravestones"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        from advstudio import stones as ST
        self.ST = ST
        f = boxed(self, "Words on the stones")
        f.pack(fill="both", expand=True, padx=6, pady=4)
        label(f, "WHEN THE WHOLE PARTY FALLS EACH CHARACTER IS BURIED; EACH TIME THE SAME ONE IS BURIED AGAIN\n"
                 "THEIR GRAVE NUMBER GOES UP AND THEIR STONE SAYS THE NEXT LINE.  AT MOST %d LETTERS A LINE;\n"
                 "AN EMPTY LINE GETS THE STANDARD WORDS.  (THE STONE ALSO SHOWS: HERE LIES <NAME> / GRAVE <N>.)"
              % ST.MAX, fg=CYAN, font=FONT_S, justify="left").grid(row=0, column=0, columnspan=6, sticky="w",
                                                                    padx=6, pady=(4, 8))
        self.vars, self.counts = [], []
        cur = ST.lines(self.pr.doc)
        for i in range(ST.N):
            r, c = (1 + i, 0) if i < 11 else (1 + i - 11, 3)
            label(f, ST.LABELS[i], font=FONT_S, fg=HI if i >= 20 else FG).grid(row=r, column=c, sticky="w", padx=6)
            v = tk.StringVar(value=cur[i])
            entry(f, v, ST.MAX + 2).grid(row=r, column=c + 1, sticky="w", pady=1)
            n = label(f, "", font=FONT_S, fg=GREY)
            n.grid(row=r, column=c + 2, sticky="w", padx=(2, 14))
            v.trace_add("write", lambda *_a, i=i: self.count(i))
            self.vars.append(v)
            self.counts.append(n)
            self.count(i)
        r = tk.Frame(f, bg=BG)
        r.grid(row=13, column=0, columnspan=6, sticky="w", padx=6, pady=8)
        button(r, "Standard words", self.standard).pack(side="left")

    def count(self, i):
        n = len(self.vars[i].get())
        self.counts[i].config(text=str(n), fg=RED if n > self.ST.MAX else GREY)

    def standard(self):
        for v, s in zip(self.vars, self.ST.DEFAULT):
            v.set(s)

    def commit(self):
        new = [v.get().upper().strip() for v in self.vars]
        new = [s if s != d else "" for s, d in zip(new, self.ST.DEFAULT)]
        new = new if any(new) else []
        if (self.pr.doc.get("stones") or []) != new:
            if new:
                self.pr.doc["stones"] = new
            else:
                self.pr.doc.pop("stones", None)
            self.app.changed()
            for msg in self.ST.check(self.pr.doc):
                self.app.say("gravestones: " + msg, RED)


TAVERN_KINDS = ["plain", "transfer out", "transfer in and out"]
from advstudio.script import TAVERN_LINE, find_taverns      # (the tavern editor's)


class TavernScreen(Screen):
    """Every tavern in the adventure: where its events are, its kind (plain, transfer out, transfer
    in and out), renaming it or changing its kind everywhere at once, and going to its events.
    A tavern is a line in an event's script; the same name in two events is the same tavern."""
    title = "Taverns"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = boxed(body, "Taverns")
        left.pack(side="left", fill="y", padx=6, pady=4)
        self.lb = listbox(left, width=40, height=16)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        self.count = label(left, "", fg=GREY, font=FONT_S, justify="left", wraplength=330)
        self.count.pack(anchor="w", padx=6)
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        box = boxed(right, "This tavern")
        box.pack(fill="x")
        r = tk.Frame(box, bg=BG)
        r.pack(anchor="w", padx=6, pady=4)
        label(r, "Name", font=FONT_S).pack(side="left")
        self.name = tk.StringVar()
        entry(r, self.name, 24).pack(side="left", padx=4)
        button(r, "Rename everywhere", self.rename).pack(side="left", padx=4)
        r = tk.Frame(box, bg=BG)
        r.pack(anchor="w", padx=6, pady=4)
        label(r, "Kind", font=FONT_S).pack(side="left")
        self.kind = tk.StringVar(value="plain")
        combo(r, TAVERN_KINDS, self.kind, 18).pack(side="left", padx=4)
        button(r, "Set everywhere", self.set_kind).pack(side="left", padx=4)
        label(box, "PLAIN: ONLY THIS ADVENTURE'S CHARACTERS.  TRANSFER OUT: THOSE LEFT HERE MAY GO ON TO ANOTHER "
                   "ADVENTURE.\nTRANSFER IN AND OUT: AND TRAVELLERS FROM OTHER ADVENTURES ARRIVE HERE "
                   "(TOOLS/TAVERN_TRANSFER.PY MOVES THEM).", fg=GREY, font=FONT_S, justify="left").pack(
            anchor="w", padx=6, pady=(0, 4))
        pb = boxed(right, "Its events (a tavern is a line in an event: tavern NAME [transfer ...])")
        pb.pack(fill="both", expand=True, pady=6)
        self.plb = listbox(pb, width=70, height=8)
        self.plb.pack(padx=6, pady=4)
        r = tk.Frame(pb, bg=BG)
        r.pack(anchor="w", padx=6)
        button(r, "Go to the event", self.go).pack(side="left", padx=2)
        label(r, "  A NEW TAVERN: IN EDIT MAPS, AN EVENT AND INSERT -> TAVERN.", fg=GREY,
              font=FONT_S).pack(side="left")
        self.msg = label(right, "", fg=GREY, font=FONT_S, justify="left", wraplength=640)
        self.msg.pack(anchor="w", padx=6)
        self.cur = None
        self.fill()

    def fill(self, keep=None):
        self.tv = find_taverns(self.pr)
        self.ids = list(self.tv)
        self.lb.delete(0, "end")
        problems = 0
        for tid in self.ids:
            t = self.tv[tid]
            kinds = {p[5] for p in t["places"]}
            bad = len(kinds) > 1 or len(t["names"]) > 1
            problems += bad
            kind = TAVERN_KINDS[kinds.pop()] if len(kinds) == 1 else ("MIXED KINDS" if kinds else "-")
            tag = ("  (START)" if t["start"] else "") + ("  (WIN)" if t.get("win") else "")
            self.lb.insert("end", "%-16s %-19s %d%s" % (tid, kind, len(t["places"]), tag))
            if bad:
                try:
                    self.lb.itemconfig("end", fg=RED)
                except Exception:
                    pass
        n = len(self.ids)
        self.count.config(text="%d TAVERN%s%s%s" % (n, "" if n == 1 else "S",
                                                    "  - THE GAME FINDS 30 AT MOST" if n > 30 else "",
                                                    "\n%d IN RED: ONE NAME WITH TWO KINDS, OR WRITTEN TWO WAYS" % problems
                                                    if problems else ""),
                          fg=RED if n > 30 or problems else GREY)
        if keep in self.ids:
            i = self.ids.index(keep)
            self.lb.selection_set(i)
            self.cur = keep
            self.show()
        else:
            self.cur = None
            self.show()

    def pick(self):
        sel = self.lb.curselection()
        if sel:
            self.cur = self.ids[sel[0]]
            self.show()

    def show(self):
        self.plb.delete(0, "end")
        if self.cur is None:
            self.name.set("")
            self.msg.config(text="")
            return
        t = self.tv[self.cur]
        self.name.set(sorted(t["names"])[0] if t["names"] else self.cur)
        kinds = [p[5] for p in t["places"]]
        self.kind.set(TAVERN_KINDS[max(set(kinds), key=kinds.count)] if kinds else "plain")
        for mname, eid, ename, x, y, k in t["places"]:
            self.plb.insert("end", "%-14s %2d,%-2d  %-22s %s" % (mname[:14], x, y, ename[:22], TAVERN_KINDS[k]))
        notes = []
        if len(t["names"]) > 1:
            notes.append("WRITTEN AS " + " / ".join(sorted(t["names"])) + " - THE SAME TAVERN (ITS FILES ARE T%s0-9)."
                         % self.cur)
        if len(set(kinds)) > 1:
            notes.append("ITS EVENTS GIVE IT DIFFERENT KINDS: SET ONE EVERYWHERE.")
        if t["start"]:
            notes.append("A NEW GAME STARTS HERE (ADVENTURE SETTINGS).")
        if t.get("win"):
            notes.append("WINNING THE GAME LEAVES THE PARTY HERE, FREE TO GO ON TO ANOTHER ADVENTURE (SETTINGS).")
        if not t["places"]:
            notes.append("NO EVENT OPENS IT: " + ("ONLY THE START OF A NEW GAME." if t["start"] else
                                                  "THE HEROES WAIT HERE FOR ANOTHER ADVENTURE'S TAVERN OF THE SAME NAME."
                                                  if t.get("win") else "NOTHING."))
        self.msg.config(text="\n".join(notes), fg=RED if len(t["names"]) > 1 or len(set(kinds)) > 1 else GREY)

    def _rewrite(self, fn):
        """Run fn(indent, name as written, kind) -> new line over this tavern's lines everywhere."""
        from advstudio.script import tavern_id
        changed = 0
        for m in self.pr.maps.values():
            for e in m.get("events", []):
                lines = (e.get("script") or "").split("\n")
                for i, line in enumerate(lines):
                    mm = TAVERN_LINE.match(line)
                    if mm and tavern_id(mm.group(2)) == self.cur:
                        k = 0 if not mm.group(3) else (1 if mm.group(3).lower() == "out" else 2)
                        new = fn(mm.group(1), mm.group(2).strip(), k)
                        if new != line:
                            lines[i] = new
                            changed += 1
                e["script"] = "\n".join(lines)
        return changed

    @staticmethod
    def _line(indent, name, k):
        return indent + "tavern " + name + ("" if k == 0 else " transfer " + TAVERN_KINDS[k].split(" ", 1)[1])

    def rename(self):
        from advstudio.script import tavern_id
        if self.cur is None:
            return
        new = self.name.get().strip()
        nid = tavern_id(new)
        if not nid:
            self.app.say("a tavern's name: letters A-Z, 0-9 and spaces", RED)
            return
        if nid != self.cur and nid in self.tv:
            if not messagebox.askyesno(APP, "There is already a tavern %s. Make the two one tavern?" % nid):
                return
        n = self._rewrite(lambda ind, name, k: self._line(ind, new, k))
        st = self.pr.doc.get("start", {}) or {}
        if st.get("tavern") and tavern_id(st["tavern"]) == self.cur:
            st["tavern"] = new
            n += 1
        w = self.pr.doc.get("win_tavern", "Heroes Rest")
        if (w or "").strip() and tavern_id(w) == self.cur:
            self.pr.doc["win_tavern"] = new
            n += 1
        if n:
            self.app.changed()
        self.app.say("renamed in %d place%s" % (n, "" if n == 1 else "s"), GREEN)
        self.fill(keep=nid)

    def set_kind(self):
        if self.cur is None:
            return
        k = TAVERN_KINDS.index(self.kind.get()) if self.kind.get() in TAVERN_KINDS else 0
        n = self._rewrite(lambda ind, name, _k: self._line(ind, name, k))
        if n:
            self.app.changed()
        self.app.say("%s: %s in %d event%s" % (self.cur, TAVERN_KINDS[k], n, "" if n == 1 else "s"), GREEN)
        self.fill(keep=self.cur)

    def go(self):
        sel = self.plb.curselection()
        if self.cur is None or not sel:
            return
        mname, eid = self.tv[self.cur]["places"][sel[0]][:2]
        self.app.show(MapScreen)
        self.app.screen.goto(mname, eid)


class NpcScreen(Screen):
    """NPCs and hirelings: characters made here who join the party by script (join npc NAME,
    hire NAME) and leave by script (npc NAME leaves) - a hireling has a fee and wages."""
    title = "NPCs and hirelings"
    NUMS = ("level", "hp", "str", "dex", "con", "int", "cha", "move", "spot")
    MONEYS = (("money_d", "Money they carry (£ s d)"), ("fee_d", "Fee to hire (£ s d)"), ("wage_d", "Wages (£ s d)"),
              ("leave_d", "Pays the party on leaving, alive"), ("pay_d", "Employer: pays the party each pay day"))

    def __init__(self, parent, app):
        super().__init__(parent, app)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = boxed(body, "NPCs and hirelings (16 at most)")
        left.pack(side="left", fill="y", padx=6, pady=4)
        self.lb = listbox(left, width=26, height=16)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        r = tk.Frame(left, bg=BG)
        r.pack()
        button(r, "New NPC", lambda: self.new("npc")).pack(side="left", padx=2)
        button(r, "New hireling", lambda: self.new("hireling")).pack(side="left", padx=2)
        button(left, "New employer", lambda: self.new("employer")).pack(pady=2)
        button(left, "Delete", self.delete).pack(pady=4)
        cb = boxed(body, "Character")
        cb.pack(side="left", fill="both", padx=6, pady=4)
        items = [""] + [it["name"] for it in self.pr.items]
        choices = {"class": P.CLASSES, "weapon": items, "armour": items, "shield": items,
                   "icon": self.pr.list_art("icons"), "kind": ["npc", "hireling", "employer"],
                   "spellbook": [""] + [it["name"] for it in self.pr.items if it.get("type") == "book"]}
        self.cv = {}
        fields = ([("kind", "Kind", None)] + SettingsScreen.PCF + [(k, t, 10) for k, t in self.MONEYS]
                  + [("paid_dead", "Wages while dead", None), ("spot", "Spots forged % / honesty %", 4)])
        choices["paid_dead"] = ["no", "yes - owed"]
        for i, (k, t, w) in enumerate(fields):
            label(cb, t, font=FONT_S).grid(row=i, column=0, sticky="w", padx=6)
            v = tk.StringVar()
            self.cv[k] = v
            (combo(cb, choices[k], v, 18) if k in choices else entry(cb, v, w)).grid(row=i, column=1, sticky="w", pady=1)
        pk = boxed(body, "What they carry (8 at most)")
        pk.pack(side="left", fill="y", padx=6, pady=4)
        self.items_lb = listbox(pk, width=18, height=8)
        self.items_lb.pack(padx=6, pady=4)
        self.item = tk.StringVar()
        combo(pk, items[1:], self.item, 16).pack(padx=6)
        rr = tk.Frame(pk, bg=BG)
        rr.pack(pady=4)
        button(rr, "Add", self.item_add).pack(side="left", padx=2)
        button(rr, "Remove", self.item_remove).pack(side="left", padx=2)
        self.used = label(pk, "", fg=CYAN, font=FONT_S, justify="left", wraplength=260)
        self.used.pack(anchor="w", padx=6, pady=6)
        wr = boxed(pk, "Pay day")
        wr.pack(fill="x", padx=6, pady=6)
        self.wdays = tk.StringVar(value=str(self.pr.doc.get("wage_days", 7)))
        r2 = tk.Frame(wr, bg=BG)
        r2.pack(anchor="w", padx=4, pady=2)
        label(r2, "Hirelings are paid every", font=FONT_S).pack(side="left")
        entry(r2, self.wdays, 4).pack(side="left", padx=2)
        label(r2, "days", font=FONT_S).pack(side="left")
        label(wr, "THE GAME ASKS BY ITSELF, ON THE FIRST STEP OF THE DAY THE\nWAGES FALL DUE: EACH HIRELING ASKS, "
                  "AND THE UNPAID LEAVE.\n0: NEVER BY ITSELF - ONLY WHEN A SCRIPT SAYS  pay wages.",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=4, pady=2)
        label(self, "SCRIPTS:  join npc Old Tam   /   npc Old Tam leaves   /   if npc Old Tam is with us\n"
                    "HIRELINGS:  hire Gorm  (the fee, then he joins)   /   pay wages  (every hireling with the party is "
                    "paid,\nor leaves - put it in a common script and call it at the gates and bridges)   /   pay wages Gorm\n"
                    "ONCE IN THE PARTY THEY ARE ORDINARY CHARACTERS: THE PLAYER PLAYS THEM, THEY SAVE, FIGHT AND CAN DIE.\n"
                    "PAYS THE PARTY ON LEAVING: GIVEN WHEN A SCRIPT SAYS  npc NAME leaves  AND THEY ARE ALIVE - A RETAINER FOR "
                    "BRINGING THEM HOME (NOT\nWHEN THEY QUIT UNPAID, ARE LEFT IN A TAVERN, OR ARE DEAD).  "
                    "WAGES WHILE DEAD: NO - A DEAD HIRELING ISN'T PAID; YES - THE WAGES ARE OWED, AND ASKED\nFOR ALL AT "
                    "ONCE AT THE FIRST PAY DAY AFTER THEY ARE RAISED (THEY WERE HIRED TO TRAVEL WITH YOU, ALIVE OR NOT).\n"
                    "SPOTS FORGED % / HONESTY %: A HIRELING - HOW LIKELY THEY ARE TO CATCH A FALSE NOTE IN THEIR WAGES. "
                    "AN EMPLOYER OR A PLAIN NPC - HOW HONESTLY THEY\nPAY THE PARTY: EACH POUND THAT FAILS IT COMES AS A FORGED "
                    "\u00a31 NOTE.  EMPLOYER: THE PARTY IS HIRED (A BODYGUARD, AN ESCORT) - THEY PAY IT EACH PAY DAY.",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=8, pady=4)
        self.cur = None
        self.show()

    def recs(self):
        return self.pr.doc.setdefault("npcs", [])

    def show(self, keep=None):
        self.lb.delete(0, "end")
        for c in self.recs():
            self.lb.insert("end", "%-10s %-8s %s" % (c.get("name", ""), c.get("kind", "npc"), c.get("class", "")))
        if keep is not None and 0 <= keep < len(self.recs()):
            self.lb.selection_set(keep)
            self.cur = keep
            self.load()

    def load(self):
        c = self.recs()[self.cur]
        for k, v in self.cv.items():
            if k in dict(self.MONEYS):
                v.set(MONEY.fmt(int(c.get(k, 0) or 0)))
            elif k == "paid_dead":
                v.set("yes - owed" if c.get(k) else "no")
            else:
                dflt = {"kind": "npc", "move": 3, "level": 1, "hp": 8, "str": 12, "dex": 12, "con": 12,
                        "int": 10, "cha": 10, "class": "fighter", "spot": 100}.get(k, "")
                v.set(str(c.get(k, dflt)))
        self.items_lb.delete(0, "end")
        for n in c.get("items", []):
            self.items_lb.insert("end", n)
        from advstudio import script as S
        nm = c.get("name", "").lower()
        uses = []
        pat = re.compile(r"(?im)^\s*(?:join\s+(?:npc\s+|hireling\s+)?|hire\s+|dismiss\s+|npc\s+)%s\b" % re.escape(nm))
        for mn in self.pr.map_names():
            for e in self.pr.maps[mn].get("events", []):
                if pat.search(e.get("script", "")):
                    uses.append("%s (%s)" % (e.get("name", ""), mn))
        self.used.config(text=("USED BY: " + ", ".join(uses[:8])) if uses else "NO EVENT USES THEM YET.")

    def commit(self):
        try:
            wd = max(0, min(254, int(self.wdays.get() or 0)))
            if self.pr.doc.get("wage_days", 7) != wd:
                self.pr.doc["wage_days"] = wd
                self.app.changed()
        except (ValueError, AttributeError):
            pass
        if self.cur is None or self.cur >= len(self.recs()):
            return
        c = self.recs()[self.cur]
        for k, v in self.cv.items():
            val = v.get().strip()
            if k in self.NUMS:
                try:
                    val = int(val or 0)
                except ValueError:
                    continue
            elif k in dict(self.MONEYS):
                try:
                    val = MONEY.parse(val or "0")
                except ValueError:
                    self.app.say("write money like  2s 6d  or  £1", RED)
                    continue
            elif k == "name":
                val = val.upper()[:10]
            elif k == "paid_dead":
                val = val.startswith("yes")
            if c.get(k) != val:
                c[k] = val
                self.app.changed()

    def pick(self):
        sel = self.lb.curselection()
        if not sel:
            return
        self.commit()
        self.cur = sel[0]
        self.load()
        self.lb.delete(self.cur)
        c = self.recs()[self.cur]
        self.lb.insert(self.cur, "%-10s %-8s %s" % (c.get("name", ""), c.get("kind", "npc"), c.get("class", "")))
        self.lb.selection_set(self.cur)

    def new(self, kind):
        self.commit()
        if len(self.recs()) >= 16:
            self.app.say("16 NPCs and hirelings at most", RED)
            return
        names = {c.get("name", "") for c in self.recs()}
        base = {"npc": "GUIDE", "hireling": "SELLSWORD", "employer": "MERCHANT"}[kind]
        n, i = base, 1
        while n in names:
            i += 1
            n = (base[:9 - len(str(i))] + str(i))[:10]
        c = {"name": n, "kind": kind, "class": "fighter" if kind == "hireling" else "thief", "level": 1,
             "hp": 8, "str": 12, "dex": 12, "con": 12, "int": 10, "cha": 10, "move": 3, "items": [],
             "money_d": 0, "fee_d": 24 if kind == "hireling" else 0, "wage_d": 12 if kind == "hireling" else 0,
             "pay_d": 240 if kind == "employer" else 0, "spot": 100}
        self.recs().append(c)
        self.app.changed()
        self.show(len(self.recs()) - 1)

    def delete(self):
        if self.cur is None:
            return
        c = self.recs()[self.cur]
        if not messagebox.askyesno(APP, "Delete %s?" % c.get("name", "")):
            return
        del self.recs()[self.cur]
        self.cur = None
        self.app.changed()
        self.show(0 if self.recs() else None)

    def item_add(self):
        if self.cur is None or not self.item.get():
            return
        c = self.recs()[self.cur]
        its = c.setdefault("items", [])
        if len(its) >= 8 - (1 if c.get("spellbook") else 0):
            self.app.say("8 things at most (a spellbook counts)", RED)
            return
        its.append(self.item.get())
        self.app.changed()
        self.load()

    def item_remove(self):
        sel = self.items_lb.curselection()
        if self.cur is None or not sel:
            return
        del self.recs()[self.cur]["items"][sel[0]]
        self.app.changed()
        self.load()


class CommonScreen(Screen):
    """Common scripts: written once, run from any event with  call NAME  (the debt collector's
    men, a speech the captain makes in five places).  Each map that uses one gets one copy of it,
    shared by all its events."""
    title = "Common scripts"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = boxed(body, "Common scripts")
        left.pack(side="left", fill="y", padx=6, pady=4)
        self.lb = listbox(left, width=30, height=18)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        r = tk.Frame(left, bg=BG)
        r.pack()
        button(r, "New", self.new).pack(side="left", padx=2)
        button(r, "Delete", self.delete).pack(side="left", padx=2)
        r = tk.Frame(left, bg=BG)
        r.pack(pady=4)
        self.name = tk.StringVar()
        entry(r, self.name, 18).pack(side="left", padx=2)
        button(r, "Rename everywhere", self.rename).pack(side="left", padx=2)
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        box = boxed(right, "The script")
        box.pack(fill="both", expand=True)
        self.msg = label(box, "", fg=GREY, font=FONT_S, justify="left", wraplength=600)
        self.txt = ScriptText(box, self.problem, self.msg, width=70, height=18)
        self.txt.pack(fill="both", expand=True, padx=6, pady=4)
        self.msg.pack(anchor="w", padx=6)
        self.used = label(right, "", fg=CYAN, font=FONT_S, justify="left", wraplength=640)
        self.used.pack(anchor="w", padx=6, pady=4)
        label(right, "AN EVENT RUNS ONE WITH  call NAME,  AND CARRIES ON AFTER IT (return LEAVES IT EARLY;\n"
                     "stop ENDS THE EVENT TOO).  IT IS WRITTEN LIKE ANY EVENT'S SCRIPT, AND MAY CALL OTHER\n"
                     "COMMON SCRIPTS (16 CALLS DEEP AT MOST).  AN EVENT'S OWN  sub  OF THE SAME NAME COMES FIRST.\n"
                     "EACH MAP THAT CALLS ONE HOLDS ONE COPY OF IT, SHARED BY ALL ITS EVENTS - SO IT SAVES ROOM\n"
                     "AS SOON AS TWO EVENTS ON A MAP USE IT.  SPELLS' SCRIPTS CAN'T CALL THEM.",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=6, pady=4)
        self.cur = None
        self.show()

    def recs(self):
        return self.pr.doc.setdefault("common_scripts", [])

    def problem(self, text):
        from advstudio.build import Names
        from advstudio import script as S
        p = S.check(text, Names(self.pr))
        return p[0] if p else None

    def show(self, keep=None):
        self.lb.delete(0, "end")
        for c in self.recs():
            self.lb.insert("end", c.get("name", ""))
        if keep is not None and 0 <= keep < len(self.recs()):
            self.lb.selection_set(keep)
            self.cur = keep
            self.load()
        elif not self.recs():
            self.cur = None
            self.txt.set("")
            self.name.set("")
            self.used.config(text="NO COMMON SCRIPTS YET: NEW MAKES ONE.")

    def users(self, name):
        """[(map, event name)] of the events that call it (directly)."""
        from advstudio import script as S
        out = []
        for mn in self.pr.map_names():
            for e in self.pr.maps[mn].get("events", []):
                if name.lower() in S.calls_out(e.get("script", "")):
                    out.append((mn, e.get("name", "")))
        return out

    def load(self):
        c = self.recs()[self.cur]
        self.name.set(c.get("name", ""))
        self.txt.set(c.get("script", ""))
        u = self.users(c.get("name", ""))
        self.used.config(text=("CALLED BY: " + ", ".join("%s (%s)" % (e, m) for m, e in u[:12])
                               + (" ..." if len(u) > 12 else "")) if u else "NO EVENT CALLS IT YET.")

    def commit(self):
        if self.cur is not None and self.cur < len(self.recs()):
            t = self.txt.get("1.0", "end-1c")
            if self.recs()[self.cur].get("script", "") != t:
                self.recs()[self.cur]["script"] = t
                self.app.changed()

    def pick(self):
        sel = self.lb.curselection()
        if not sel:
            return
        self.commit()
        self.cur = sel[0]
        self.load()

    @staticmethod
    def clean(name):
        return re.sub(r"\s+", " ", (name or "").strip())

    def new(self):
        self.commit()
        n, k = "leg breakers", 1
        names = {c.get("name", "").lower() for c in self.recs()}
        while n in names:
            k += 1
            n = "leg breakers %d" % k
        self.recs().append({"name": n, "script": 'say "TWO LARGE MEN STEP OUT OF THE SHADOWS."\npause\n'})
        self.app.changed()
        self.show(len(self.recs()) - 1)

    def delete(self):
        if self.cur is None:
            return
        c = self.recs()[self.cur]
        u = self.users(c.get("name", ""))
        if not messagebox.askyesno(APP, "Delete the common script %s?%s" % (
                c.get("name", ""), "\n\n%d event(s) call it: they won't compile until it is back." % len(u)
                if u else "")):
            return
        del self.recs()[self.cur]
        self.cur = None
        self.app.changed()
        self.show(0 if self.recs() else None)

    def rename(self):
        if self.cur is None:
            return
        self.commit()
        new = self.clean(self.name.get())
        old = self.recs()[self.cur].get("name", "")
        if not new or not re.match(r"^[A-Za-z0-9 _'-]+$", new):
            self.app.say("a common script's name: letters, numbers, spaces", RED)
            return
        if new.lower() != old.lower() and any(c.get("name", "").lower() == new.lower() for c in self.recs()):
            self.app.say("there is already a common script called %s" % new, RED)
            return
        pat = re.compile(r"(?im)^(\s*call\s+)%s\s*$" % re.escape(old))
        n = 0
        texts = [e for mn in self.pr.map_names() for e in self.pr.maps[mn].get("events", [])] + self.recs()
        for e in texts:
            t, k = pat.subn(lambda m: m.group(1) + new, e.get("script", ""))
            if k:
                e["script"] = t
                n += k
        self.recs()[self.cur]["name"] = new
        self.app.changed()
        self.show(self.cur)
        self.app.say("renamed; %d call%s changed" % (n, "" if n == 1 else "s"), GREEN)


class RumourScreen(Screen):
    """Tavern rumours, map by map.  Each is a journal entry (true or false) that belongs to a map;
    the statement  rumour  in an event on that map tells one at random, by its entry number, and
    the rumour itself is read in the printed journal - the Gold Box way."""
    title = "Tavern rumours"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        from advstudio import quests as Q
        self.Q = Q
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = boxed(body, "Rumours of a map")
        left.pack(side="left", fill="y", padx=6, pady=4)
        r = tk.Frame(left, bg=BG)
        r.pack(anchor="w", padx=6, pady=4)
        label(r, "Map", font=FONT_S).pack(side="left")
        self.map = tk.StringVar()
        maps = list(self.pr.maps)
        have = [m for m in maps if Q.rumours(self.pr.doc, m)]
        self.map.set((have or maps or [""])[0])
        cb = combo(r, maps, self.map, 22)
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.change_map())
        self.lb = listbox(left, width=40, height=16)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        r = tk.Frame(left, bg=BG)
        r.pack()
        button(r, "New", self.new).pack(side="left", padx=2)
        button(r, "New false", lambda: self.new(True)).pack(side="left", padx=2)
        button(r, "Delete", self.delete).pack(side="left", padx=2)
        r = tk.Frame(left, bg=BG)
        r.pack(pady=4)
        label(r, "Move to map", font=FONT_S).pack(side="left")
        self.moveto = tk.StringVar()
        combo(r, maps, self.moveto, 16).pack(side="left", padx=2)
        button(r, "Move", self.move).pack(side="left", padx=2)
        button(left, "Export journal (HTML, text, PDF)", self.export, fg=GREEN).pack(pady=4)
        self.count = label(left, "", fg=GREY, font=FONT_S, justify="left", wraplength=330)
        self.count.pack(anchor="w", padx=6)

        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        lead = boxed(right, "What the game says (this map)")
        lead.pack(fill="x")
        self.lead = tk.StringVar()
        entry(lead, self.lead, 80).pack(anchor="w", padx=6, pady=4)
        self.lead.trace_add("write", lambda *a: self.show_lead())
        self.preview = label(lead, "", fg=CYAN, font=FONT_S, justify="left", wraplength=640)
        self.preview.pack(anchor="w", padx=6)
        label(lead, "{entry} IS WHERE THE ENTRY'S NUMBER GOES (LEFT OUT: \"READ JOURNAL ENTRY N.\" IS ADDED).",
              fg=GREY, font=FONT_S).pack(anchor="w", padx=6, pady=(0, 4))
        box = boxed(right, "The rumour (printed in the journal)")
        box.pack(fill="both", expand=True, pady=4)
        r = tk.Frame(box, bg=BG)
        r.pack(anchor="w", padx=6, pady=4)
        self.name = tk.StringVar()
        self.false = tk.BooleanVar()
        label(r, "Name (for {journal NAME})", font=FONT_S).pack(side="left")
        entry(r, self.name, 28).pack(side="left", padx=4)
        self.num = label(r, "", fg=HI)
        self.num.pack(side="left", padx=8)
        tk.Checkbutton(box, text="FALSE (IDLE TALK, A LIE, A RED HERRING)", variable=self.false, bg=BG, fg=FG,
                       selectcolor=PANEL, activebackground=BG, font=FONT_S).pack(anchor="w", padx=6)
        self.txt = tk.Text(box, width=70, height=12, wrap="word", bg="#000040", fg=FG, insertbackground=HI,
                           font=FONT_S, undo=True)
        self.txt.pack(fill="both", expand=True, padx=6, pady=4)
        label(right, "PUT  rumour  IN AN EVENT ON THIS MAP (AN INN'S \"HEAR THE TALES\", A DRUNK IN THE CORNER).\n"
                     "EACH TIME IT TELLS ONE OF THE MAP'S RUMOURS AT RANDOM, BY ITS JOURNAL ENTRY NUMBER.\n"
                     "RUMOURS ARE JOURNAL ENTRIES: THEY ARE PRINTED AND SHUFFLED WITH THE REST (EDIT JOURNAL).",
              fg=GREY, font=FONT_S, justify="left").pack(anchor="w", padx=6, pady=4)
        self.cur = None
        self.change_map(first=True)

    # ---- the map
    def rs(self):
        return self.Q.rumours(self.pr.doc, self.map.get())

    def change_map(self, first=False):
        if not first:
            self.commit()
        self.cur = None
        self.shown_map = self.map.get()
        self.lead.set(self.pr.doc.get("rumour_lead", {}).get(self.shown_map, ""))
        self.fill()
        self.show()

    def commit_lead(self):
        mn = getattr(self, "shown_map", "")
        if not mn:
            return
        leads = self.pr.doc.setdefault("rumour_lead", {})
        v = " ".join(self.lead.get().split())
        if v != leads.get(mn, ""):
            if v:
                leads[mn] = v
            else:
                leads.pop(mn, None)
            self.app.changed()

    def show_lead(self):
        try:
            self.preview.config(text="EG: " + self.Q.rumour_lines({"journal": {"entries": [
                {"name": "x", "rumour": "m"}], "numbers": {"x": 12}}, "rumour_lead": {
                "m": self.lead.get()}}, "m")[0][1].replace("{entry}", "12").replace("{ENTRY}", "12").upper())
        except Exception:
            self.preview.config(text="")

    def told(self):
        k = self.map.get().strip().lower()
        out = []
        for mn, m in self.pr.maps.items():
            for ev in m.get("events", []):
                for ln in ev.get("script", "").split("\n"):
                    mm = re.match(r"\s*(?:rumou?rs?|tales)\b\s*(.*)$", ln, re.I)
                    if mm and (mm.group(1).strip('" ').lower() or mn.lower()) == k:
                        out.append("%s: %s" % (mn, ev.get("name") or ev.get("id")))
        return out

    def fill(self, keep=None):
        nums = self.Q.numbers(self.pr.doc)
        self.lb.delete(0, "end")
        for e in self.rs():
            words = " ".join(e.get("text", "").split())
            self.lb.insert("end", "%3d %s%s" % (nums[e["name"].strip().lower()],
                                                "(FALSE) " if e.get("false") else "", words[:28] or e["name"]))
        if keep is not None and keep < len(self.rs()):
            self.lb.selection_set(keep)
        told = self.told()
        n_false = sum(1 for e in self.rs() if e.get("false"))
        self.count.config(text=("%d RUMOURS, %d FALSE.\n" % (len(self.rs()), n_false)) +
                          ("TOLD BY: " + "; ".join(told) if told else
                           "NO EVENT TELLS THEM YET: PUT  rumour  IN AN EVENT ON THIS MAP.").upper(),
                          fg=GREY if told or not self.rs() else HI)

    def pick(self):
        sel = self.lb.curselection()
        if sel:
            self.commit_entry()
            self.cur = sel[0]
            self.show()

    def show(self):
        rs = self.rs()
        e = rs[self.cur] if self.cur is not None and self.cur < len(rs) else None
        self.name.set(e["name"] if e else "")
        self.false.set(bool(e.get("false")) if e else False)
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", e.get("text", "") if e else "")
        self.num.config(text=("ENTRY %d" % self.Q.numbers(self.pr.doc)[e["name"].strip().lower()]) if e else "")

    def commit_entry(self):
        rs = self.Q.rumours(self.pr.doc, getattr(self, "shown_map", ""))
        if self.cur is None or self.cur >= len(rs):
            return
        e = rs[self.cur]
        name = self.name.get().strip() or e["name"]
        new = {"text": self.txt.get("1.0", "end-1c"), "false": bool(self.false.get())}
        if name.lower() != e["name"].lower():                   # renamed: keep its number
            ents = self.Q.journal(self.pr.doc)["entries"]
            if name.lower() in [x["name"].lower() for x in ents if x is not e]:
                self.app.say("there is already a journal entry called %r" % name, RED)
            else:
                nums = self.Q.journal(self.pr.doc)["numbers"]
                nums[name.lower()] = nums.pop(e["name"].strip().lower(), None) or 0
                new["name"] = name
        if any(e.get(k) != v for k, v in new.items()):
            e.update(new)
            self.app.changed()

    def commit(self):
        self.commit_entry()
        self.commit_lead()

    # ---- buttons
    def new(self, false=False):
        mn = self.map.get()
        if not mn:
            return
        self.commit_entry()
        self.Q.journal(self.pr.doc)["entries"].append(
            {"name": self.Q.new_rumour_name(self.pr.doc, mn), "text": "", "false": false, "quest": "",
             "rumour": mn})
        self.Q.numbers(self.pr.doc)
        self.app.changed()
        self.cur = len(self.rs()) - 1
        self.fill(self.cur)
        self.show()
        self.txt.focus_set()

    def delete(self):
        rs = self.rs()
        if self.cur is None or self.cur >= len(rs):
            return
        e = rs[self.cur]
        if not messagebox.askyesno(APP, "Delete this rumour (journal entry %s)?" % e["name"]):
            return
        self.Q.journal(self.pr.doc)["entries"].remove(e)
        self.Q.numbers(self.pr.doc)
        self.cur = None
        self.app.changed()
        self.fill()
        self.show()

    def move(self):
        to = self.moveto.get()
        rs = self.rs()
        if not to or to == self.map.get() or self.cur is None or self.cur >= len(rs):
            return
        self.commit_entry()
        rs[self.cur]["rumour"] = to
        self.app.changed()
        self.app.say("moved to the rumours of %s" % to, GREEN)
        self.cur = None
        self.fill()
        self.show()

    def export(self):
        self.commit()
        base = os.path.join(self.pr.root, "journal")
        n = self.Q.export_html(self.pr.doc, base + ".html")
        self.Q.export_text(self.pr.doc, base + ".txt")
        self.Q.export_pdf(self.pr.doc, base + ".pdf")
        self.app.say("journal written: %d entries, rumours among them (%s.html / .txt / .pdf)" % (n, base), GREEN)


class WheelScreen(Screen):
    """The code wheel's words.  Authors only ever pick a word (and the class it is for): which
    pair of marks spells it is the studio's business, worked out when the wheel is shuffled and
    printed.  Renaming a word here renames it in every script that uses it."""
    title = "Secret marks & code wheel"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        from advstudio import marks as MK
        self.MK = MK
        w = self.pr.doc.get("wheel") or {}
        self.seed = w.get("seed", MK.DEFAULT["seed"])
        self.orig = MK.words_of(self.pr.doc)            # (to rename words in the scripts)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        f = boxed(body, "Code words")
        f.pack(side="left", fill="y", padx=6, pady=4)
        label(f, "THE WORDS THE SECRET MARKS CAN SAY: UP TO 12, AT MOST 11 LETTERS.\n"
                 "YOU ONLY EVER CHOOSE A WORD; THE STUDIO CHOOSES THE MARKS.\n"
                 "IN AN EVENT: SECRET MARK -> CLASS + WORD -> INSERT MARK.",
              fg=CYAN, font=FONT_S, justify="left").grid(row=0, column=0, columnspan=3, sticky="w", padx=6, pady=(4, 8))
        self.words, self.used_lbl = [], []
        for i in range(MK.N):
            label(f, "%2d" % (i + 1), font=FONT_S).grid(row=1 + i, column=0, sticky="w", padx=6)
            v = tk.StringVar(value=self.orig[i] if i < len(self.orig) else "")
            entry(f, v, 14).grid(row=1 + i, column=1, sticky="w", pady=1)
            u = label(f, "", fg=GREY, font=FONT_S)
            u.grid(row=1 + i, column=2, sticky="w", padx=4)
            v.trace_add("write", lambda *_a: self.redraw())
            self.words.append(v)
            self.used_lbl.append(u)
        rr = tk.Frame(f, bg=BG)
        rr.grid(row=2 + MK.N, column=0, columnspan=3, sticky="w", padx=6, pady=8)
        button(rr, "Export wheel", self.export).pack(side="left", padx=2)
        button(rr, "Shuffle the wheel", self.shuffle).pack(side="left", padx=2)
        button(rr, "Draw default marks into font", self.glyphs).pack(side="left", padx=2)
        self.info = label(f, "", fg=GREY, font=FONT_S, justify="left")
        self.info.grid(row=3 + MK.N, column=0, columnspan=3, sticky="w", padx=6)

        g = boxed(body, "Preview")
        g.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        label(g, "HOW A MESSAGE LOOKS IN THE GAME", fg=CYAN, font=FONT_S).pack(anchor="w", padx=6, pady=(4, 2))
        r = tk.Frame(g, bg=BG)
        r.pack(anchor="w", padx=6)
        self.pv_cls = tk.StringVar(value="thief")
        combo(r, MK.CLASSES, self.pv_cls, 8).pack(side="left", padx=2)
        self.pv_word = tk.StringVar(value=self.orig[0] if self.orig else "")
        self.pv_combo = combo(r, self.orig, self.pv_word, 13)
        self.pv_combo.configure(postcommand=lambda: self.pv_combo.configure(values=self.current()["words"]))
        self.pv_combo.pack(side="left", padx=2)
        self.pv_cls.trace_add("write", lambda *_a: self.preview())
        self.pv_word.trace_add("write", lambda *_a: self.preview())
        self.pv = tk.Canvas(g, width=440, height=150, bg="black", highlightthickness=0)
        self.pv.pack(anchor="w", padx=6, pady=6)
        self.pv_txt = label(g, "", fg=GREY, font=FONT_S, justify="left", wraplength=440)
        self.pv_txt.pack(anchor="w", padx=6)
        label(g, "WHERE THE WORDS ARE USED", fg=CYAN, font=FONT_S).pack(anchor="w", padx=6, pady=(10, 2))
        self.uses = listbox(g, width=54, height=10)
        self.uses.pack(anchor="w", padx=6, pady=2)
        self.redraw()

    # ---------------------------------------------------------------- the words
    def current(self):
        out = []
        for v in self.words:
            x = " ".join(v.get().upper().split())
            if x and x not in out:
                out.append(x)
        return {"words": out, "seed": self.seed}

    def usage(self):
        """[(word, class, map, event)] for every {mark CLASS WORD} in the scripts."""
        import re as _re
        out = []
        for mname, m in self.pr.maps.items():
            for e in m.get("events", []):
                code = "\n".join(ln for ln in e.get("script", "").split("\n") if not ln.lstrip().startswith("#"))
                for k in _re.finditer(r"\{mark\s+(\w+)\s+([^}]+)\}", code, _re.I):
                    if k.group(1).lower() in self.MK.CLASSES:
                        out.append((" ".join(k.group(2).upper().split()), k.group(1).lower(), mname, e.get("name")))
        return out

    def renames(self):
        """{old word: new word} for words edited in place (same row, changed text)."""
        out = {}
        for i, v in enumerate(self.words):
            new = " ".join(v.get().upper().split())
            if i < len(self.orig) and new and new != self.orig[i]:
                out[self.orig[i]] = new
        return out

    def redraw(self):
        MK = self.MK
        cur = self.current()["words"]
        uses = self.usage()
        ren = self.renames()
        for i, v in enumerate(self.words):
            wd = " ".join(v.get().upper().split())
            old = self.orig[i] if i < len(self.orig) else None
            n = sum(1 for u in uses if u[0] in (wd, old))
            txt, col = ("USED %d" % n if n else ""), GREY
            if len(wd) > MK.L:
                txt, col = "TOO LONG", RED
            elif old and not wd and n:
                txt, col = "STILL USED %d!" % n, RED
            elif old in ren and n:
                txt, col = "RENAMED IN %d" % n, GREEN
            self.used_lbl[i].config(text=txt, fg=col)
        self.uses.delete(0, "end")
        for wd, c, mname, ev in sorted(uses):
            self.uses.insert("end", "%-12s %-8s %s / %s" % (ren.get(wd, wd), c.upper(), mname, ev))
        lay = MK.layout({"wheel": self.current()})
        self.info.config(text="%d WORDS.  THE PRINTED WHEEL'S MIDDLE DISC HAS %d HOLES TO CUT." % (
            len(cur), len(MK._hole_runs(lay))), fg=GREY)
        self.preview(lay)

    def preview(self, lay=None):
        """The text as the game shows it: the two marks, drawn from the adventure's font."""
        MK = self.MK
        cv = self.pv
        cv.delete("all")
        doc = {"wheel": self.current()}
        lay = lay or MK.layout(doc)
        c, wd = self.pv_cls.get(), " ".join(self.pv_word.get().upper().split())
        if wd not in lay["words"]:
            self.pv_txt.config(text="PICK A CLASS AND A WORD.", fg=GREY)
            return
        i, j = MK.pair_for(doc, c, wd, lay)
        try:
            font = self.pr.image("art/font.png").convert("RGB")
        except Exception:
            font = None
        self._imgs = []
        cv.create_text(16, 24, text="CHALKED ON THE DOOR:", fill="#a0a0ff", font=FONT_S, anchor="w")
        for n, k in enumerate((i, j)):
            if font is None:
                break
            code = MK.SLOTS[k]
            im = font.crop(((code % 16) * 8, (code // 16) * 8, (code % 16) * 8 + 8, (code // 16) * 8 + 8))
            ph = ImageTk.PhotoImage(im.resize((64, 64), Image.NEAREST))
            self._imgs.append(ph)
            cv.create_image(40 + n * 76, 90, image=ph, anchor="w")
        cv.create_text(210, 90, text="\u2192  %s" % wd, fill=GREEN, font=FONT, anchor="w")
        reads = ", ".join("%s: %s" % (o.upper(), MK.read(lay, i, j, o).rstrip("\u00b7"))
                          for o in MK.CLASSES if o != c)
        self.pv_txt.config(text="WITH A %s IN THE PARTY THE GAME SHOWS THESE TWO MARKS; THE %s'S WINDOW OF THE "
                                "WHEEL READS %s.  OTHER WINDOWS READ  %s.  WITHOUT A %s, THE GAME SHOWS A PAIR "
                                "THAT SPELLS NOTHING." % (c.upper(), c.upper(), wd, reads, c.upper()), fg=GREY)

    # ---------------------------------------------------------------- actions
    def shuffle(self):
        if not messagebox.askyesno(APP, "Deal a new wheel?\n\nNew pairs of marks for every word, new holes and "
                                        "letters. Scripts stay as they are (they name words, not marks), but a "
                                        "wheel already printed for players won't match: print the new one."):
            return
        self.seed = self.MK.shuffle_seed()
        self.redraw()

    def glyphs(self):
        if not messagebox.askyesno(APP, "Draw the twelve default marks over the font characters\n"
                                        "@ [ ] ^ \u2190 # $ * ; < = > ?"):
            return
        im = self.MK.draw_default_glyphs(self.pr.image("art/font.png").convert("RGB"))
        self.pr.set_image("art/font.png", im)
        self.app.changed()
        self.redraw()

    def export(self):
        self.commit()
        path = os.path.join(self.pr.root, "code_wheel.html")
        self.MK.wheel_html(self.pr.doc, self.pr.image("art/font.png"), path)
        self.app.say("code wheel written to %s - print the three pages at actual size, cut out the discs, the "
                     "holes and the windows, and pin them through the centre" % path, GREEN)

    def commit(self):
        import re as _re
        new = self.current()
        ren = self.renames()
        if ren:                                         # rename the words in the scripts too
            for m in self.pr.maps.values():
                for e in m.get("events", []):
                    src = e.get("script", "")

                    def sub(k):
                        wd = " ".join(k.group(2).upper().split())
                        return "{mark %s %s}" % (k.group(1), ren[wd]) if wd in ren else k.group(0)
                    out = _re.sub(r"\{mark\s+(\w+)\s+([^}]+)\}", sub, src, flags=_re.I)
                    if out != src:
                        e["script"] = out
            self.app.changed()
        self.orig = [" ".join(v.get().upper().split()) for v in self.words]
        if self.pr.doc.get("wheel") != new:
            self.pr.doc["wheel"] = new
            self.app.changed()


class MagicScreen(Screen):
    """The kinds of magic (up to 4): their names, the classes that use them and their spell slots."""
    title = "Kinds of magic"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        from advstudio import magic as MG
        self.MG = MG
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        lb = boxed(body, "Kinds (up to 4)")
        lb.pack(side="left", fill="y")
        self.lb = listbox(lb, width=18, height=6)
        self.lb.pack(padx=6, pady=4)
        on_select(self.lb, self.pick)
        r = tk.Frame(lb, bg=BG)
        r.pack(pady=4)
        button(r, "New", self.new).pack(side="left", padx=2)
        button(r, "Delete", self.delete).pack(side="left", padx=2)
        f = boxed(body, "Kind of magic")
        f.pack(side="left", fill="both", expand=True, padx=6)
        self.v = {"name": tk.StringVar(), "classes": tk.StringVar()}
        label(f, "Name", font=FONT_S).grid(row=0, column=0, sticky="w", padx=6)
        entry(f, self.v["name"], 16).grid(row=0, column=1, columnspan=3, sticky="w")
        label(f, "MEMORISATION SLOTS A CASTER OF EACH LEVEL HAS.  A SPELL TAKES AS MANY SLOTS AS ITS LEVEL;\n"
                 "ANOTHER COPY OF A SPELL ALREADY MEMORISED TAKES HALF, ROUNDED UP (TWO LEVEL 3s: 3 + 2 = 5).\n"
                 "AT MOST %d SPELLS MEMORISED IN ALL." % MG.MAX_MEM, fg=CYAN, font=FONT_S,
              justify="left").grid(row=2, column=0, columnspan=8, sticky="w", padx=6, pady=(8, 2))
        label(f, "CASTER", font=FONT_S).grid(row=3, column=0, sticky="w", padx=6)
        label(f, "SLOTS", font=FONT_S).grid(row=3, column=1, padx=2)
        self.grid = []
        for lv in range(MG.LEVELS):
            label(f, "LEVEL %d" % (lv + 1), font=FONT_S).grid(row=4 + lv, column=0, sticky="w", padx=6)
            v = tk.StringVar()
            entry(f, v, 4).grid(row=4 + lv, column=1, padx=2, pady=1)
            self.grid.append(v)
        label(f, "WHOEVER CARRIES A SPELLBOOK OF THIS KIND CASTS IT, WITH THE SLOTS OF THEIR OWN LEVEL (ABOVE 12: LEVEL 12).\n"
                 "THEY CAN MEMORISE ANY SPELL IN THEIR BOOK THEY HAVE THE SLOTS FOR, AND CAST ANY SPELL THEY HAVE MEMORISED.\n"
                 "BOOKS ARE MADE IN EDIT ITEMS.",
              fg=GREY, font=FONT_S, justify="left").grid(row=4 + MG.LEVELS, column=0, columnspan=8, sticky="w",
                                                         padx=6, pady=8)
        self.cur = None
        self.fill()

    def kinds(self):
        return self.pr.doc.setdefault("magic", [])

    def fill(self, keep=None):
        self.lb.delete(0, "end")
        if getattr(self.lb, "sel_state", None): self.lb.sel_state["last"] = None
        for k in self.kinds():
            self.lb.insert("end", k.get("name", ""))
        if keep is not None and keep < len(self.kinds()):
            self.lb.selection_set(keep)
            self.pick()

    def pick(self):
        self.commit()
        sel = self.lb.curselection()
        if not sel:
            return
        self.cur = sel[0]
        k = self.kinds()[self.cur]
        self.v["name"].set(k.get("name", ""))
        self.v["classes"].set(k.get("classes", ""))
        for lv, n in enumerate(self.MG.point_table(k)):
            self.grid[lv].set(str(n))

    def commit(self):
        if self.cur is None or self.cur >= len(self.kinds()):
            return
        k = self.kinds()[self.cur]
        name = self.v["name"].get().strip() or k.get("name", "")
        classes = k.get("classes", "")
        points = []
        for lv in range(self.MG.LEVELS):
            try:
                points.append(max(0, min(self.MG.MAX_POINTS, int(self.grid[lv].get() or 0))))
            except ValueError:
                points.append(0)
        new = {"name": name, "classes": classes, "points": points}
        if any(k.get(x) != new[x] for x in new):
            k.pop("slots", None)
            old = k.get("name", "")
            k.update(new)
            if old and old != name:
                for s in self.pr.spells:
                    if s.get("kind") == old:
                        s["kind"] = name
                for it in self.pr.items:
                    if it.get("magic") == old:
                        it["magic"] = name
                self.lb.delete(self.cur)
                self.lb.insert(self.cur, name)
                self.lb.selection_set(self.cur)
            self.app.changed()
            for p in self.MG.check_slots(k):
                self.app.say("%s: %s" % (name, p), RED)

    def new(self):
        self.commit()
        if len(self.kinds()) >= self.MG.MAX_KINDS:
            self.app.say("at most %d kinds of magic" % self.MG.MAX_KINDS, RED)
            return
        self.kinds().append({"name": "New magic %d" % (len(self.kinds()) + 1), "classes": "",
                             "points": list(self.MG.ARCANE_POINTS)})
        self.app.changed()
        self.cur = None
        self.fill(len(self.kinds()) - 1)

    def delete(self):
        if self.cur is None:
            return
        name = self.kinds()[self.cur].get("name", "")
        n = sum(1 for s in self.pr.spells if s.get("kind") == name)
        if not messagebox.askyesno(APP, "Delete the kind of magic %s?%s" % (
                name, "\n\n%d spells are of this kind; they will need another." % n if n else "")):
            return
        del self.kinds()[self.cur]
        self.cur = None
        self.app.changed()
        self.fill()


class ShopScreen(RecordScreen):
    """Shops: what each sells and for how much.  An event opens one with  shop NAME ."""
    title = "Shops"
    KIND = "Shop"
    HELP = ("IN AN EVENT'S SCRIPT:  shop Brom's Smithy   (Insert -> Open a shop)\n"
            "THE PARTY BUYS WITH THE NUMBER KEYS, M TURNS THE PAGE, S SELLS, L LEAVES.\n"
            "SELLING: THE SHOP BUYS BACK WHAT IT SELLS, AT THE PERCENTAGE BELOW, FROM THE PACK.\n"
            "THE PLAYER COUNTS OUT THE MONEY (L S D N F); THE SHOP GIVES CHANGE FROM ITS TILL - NOTES\n"
            "TOO IF IT TAKES THEM.  A DISHONEST SHOP SLIPS FORGED NOTES INTO THE CHANGE (THAT % OF THEM).\n"
            "SPOTS FORGED NOTES: THE CHANCE IT REFUSES EACH FORGED NOTE IT IS HANDED; THE REST PASS.\n"
            "THE TILL: THE SHOP GIVES CHANGE AND PAYS FOR WHAT IT BUYS ONLY FROM ITS CASH.\n"
            "A PAWNBROKER BUYS ANYTHING THE PARTY CARRIES (PAYS % OF ITS WORTH) AND SELLS WHAT HE HAS BOUGHT\n"
            "(AT 'SELLS AT' % OF ITS WORTH) FROM A SHELF OF 16 - 'WHAT IT SELLS' IS HIS SHELF AT THE START.\n"
            "UP TO 6 PAWNBROKERS, EACH WITH HIS OWN SHELF: KEPT ON THE SAVE DRIVE AND IN EVERY SAVED GAME,\n"
            "SO LOADING A GAME PUTS THE SHELVES BACK AS THEY WERE - NOTHING CAN BE SOLD TWICE.\n"
            "WHAT IT TAKES GOES IN THE TILL; AS THE PARTY WALKS, THE TILL SLOWLY FILLS BACK UP TO\n"
            "THE CASH BELOW.  AT MOST 16 SHOPS.\n"
            "CASH IN THE TILL: POUNDS ALONE (£2) ARE SPLIT THE USUAL WAY - HALF IN SOVEREIGNS, MOST OF THE REST IN\n"
            "SHILLINGS, A LITTLE IN PENCE.  NAME THE COINS TO CHOOSE THEM: 300d IS 300 PENNIES; £1 10s 60d AS WRITTEN.\n"
            "NOTES IN THE TILL: EMPTY - HALF ITS POUNDS AS £1 NOTES (IF IT TAKES NOTES).  OR SAY WHICH: 2 x £5, 4 x £1\n"
            "(ON TOP OF THE CASH; 0 x £1 FOR NONE).  NOTES AREN'T TOPPED UP AS THE TILL REFILLS.")
    DEFAULT = {"title": "", "greeting": "Welcome! What will it be?", "farewell": "Come again!",
               "picture": "", "items": [], "buys": True, "sell_percent": 50, "cash_d": 480, "notes": True,
               "dishonest": 0, "spot": 100, "kind": "shop", "markup": 100}
    FIELDS = [("name", "Name", "text", 22), ("kind", "Kind", "choice", ["shop", "pawnbroker"]),
              ("title", "Sign over the door", "text", 30),
              ("greeting", "Greeting", "text", 40), ("farewell", "Farewell", "text", 40),
              ("picture", "Picture", "choice", None), ("buys", "Buys things back", "choice", ["yes", "no"]),
              ("sell_percent", "Pays (% of price)", "int", 4), ("cash_d", "Cash in the till", "till", 14),
              ("notes", "Takes bank notes", "choice", ["yes", "no"]),
              ("till_notes", "Notes in the till (2 x £5, 4 x £1)", "tnotes", 16),
              ("spot", "Spots forged notes %", "int", 4),
              ("dishonest", "Dishonest % (forged notes in change)", "int", 4),
              ("markup", "Pawnbroker sells at (% of worth)", "int", 4)]

    def __init__(self, parent, app):
        self.FIELDS = [(k, t, kind, (lambda: ["(none)"] + app.project.list_art("pictures")) if k == "picture" else e)
                       for k, t, kind, e in ShopScreen.FIELDS]
        self.wares_lb = None
        super().__init__(parent, app)
        w = tk.Frame(self.form, bg=BG)
        w.grid(row=len(self.FIELDS) + 1, column=0, columnspan=3, sticky="w", padx=6, pady=4)
        label(w, "WHAT IT SELLS", fg=CYAN, font=FONT_S).grid(row=0, column=0, columnspan=4, sticky="w")
        self.wares_lb = listbox(w, width=36, height=10)
        self.wares_lb.grid(row=1, column=0, rowspan=6, sticky="n")
        on_select(self.wares_lb, self.pick_ware)
        self.w_item = tk.StringVar()
        self.w_price = tk.StringVar()
        label(w, "ITEM", font=FONT_S).grid(row=1, column=1, sticky="w", padx=6)
        self.w_combo = combo(w, [it["name"] for it in self.pr.items], self.w_item, 18)
        self.w_combo.grid(row=1, column=2, sticky="w")
        self.w_combo.bind("<<ComboboxSelected>>", lambda e: self.default_price())
        label(w, "PRICE (£ S D)", font=FONT_S).grid(row=2, column=1, sticky="w", padx=6)
        entry(w, self.w_price, 12).grid(row=2, column=2, sticky="w")
        bb = tk.Frame(w, bg=BG)
        bb.grid(row=3, column=1, columnspan=2, sticky="w", padx=6, pady=4)
        for t, cmd in (("Add", self.add_ware), ("Change", self.change_ware), ("Remove", self.remove_ware),
                       ("Up", lambda: self.move_ware(-1)), ("Down", lambda: self.move_ware(1))):
            button(bb, t, cmd).pack(side="left", padx=1)
        pp = tk.Frame(w, bg=BG)                       # a shop's prices from the items' worth
        pp.grid(row=6, column=1, columnspan=2, sticky="w", padx=6, pady=4)
        self.w_pct = tk.StringVar(value="100")
        label(pp, "PRICES AT", font=FONT_S).pack(side="left")
        entry(pp, self.w_pct, 5).pack(side="left", padx=2)
        label(pp, "% OF WORTH", font=FONT_S).pack(side="left")
        button(pp, "Set every price", self.set_prices).pack(side="left", padx=4)
        button(w, "Show the script", self.show_script).grid(row=4, column=1, columnspan=2, sticky="w", padx=6)
        self.w_msg = label(w, "", fg=GREY, font=FONT_S)
        self.w_msg.grid(row=5, column=1, columnspan=2, sticky="w", padx=6)
        self.show_wares()

    def records(self):
        return self.pr.doc.setdefault("shops", [])

    def pick(self):
        super().pick()
        if self.cur is not None:
            rec = self.records()[self.cur]
            self.v["buys"].set("yes" if rec.get("buys", True) else "no")
            self.v["notes"].set("yes" if rec.get("notes", True) else "no")
            self.v["dishonest"].set(str(rec.get("dishonest", 0)))
            self.v["spot"].set(str(rec.get("spot", 100)))
            self.v["picture"].set(rec.get("picture") or "(none)")
            self.v["kind"].set(rec.get("kind", "shop"))
            self.v["markup"].set(str(rec.get("markup", 100)))
            if getattr(self, "w_pct", None) is not None:
                self.w_pct.set(str(rec.get("price_pct", 100)))
        self.show_wares()

    def commit(self):
        if self.cur is None or self.cur >= len(self.records()):
            return
        rec = self.records()[self.cur]
        before = (rec.get("buys"), rec.get("picture"), rec.get("notes"))
        super().commit()
        rec["buys"] = rec.get("buys") not in ("no", False)
        rec["notes"] = rec.get("notes") not in ("no", False)
        rec["dishonest"] = max(0, min(100, int(rec.get("dishonest", 0) or 0)))
        rec["kind"] = "pawnbroker" if rec.get("kind") == "pawnbroker" else "shop"
        try:
            rec["markup"] = max(1, min(255, int(rec.get("markup", 100))))
        except ValueError:
            rec["markup"] = 100
        try:
            rec["spot"] = max(0, min(100, int(rec.get("spot", 100))))
        except ValueError:
            rec["spot"] = 100
        if rec.get("picture") == "(none)":
            rec["picture"] = ""
        if (rec.get("buys"), rec.get("picture"), rec.get("notes")) != before:
            self.app.changed()

    def show_wares(self, keep=None):
        if self.wares_lb is None:
            return
        self.wares_lb.delete(0, "end")
        if getattr(self.wares_lb, "sel_state", None): self.wares_lb.sel_state["last"] = None
        if self.cur is None:
            return
        wares = self.records()[self.cur].get("items", [])
        for wv in wares:
            self.wares_lb.insert("end", "%-22s %11s" % (wv["item"], MONEY.fmt(self.ware_price(wv))))
        self.w_msg.config(text="%d ITEMS%s" % (len(wares), "" if len(wares) <= 30 else " - A LOT FOR ONE SHOP"), fg=GREY)
        if keep is not None and 0 <= keep < len(wares):
            self.wares_lb.selection_set(keep)

    def ware_sel(self):
        sel = self.wares_lb.curselection() if self.wares_lb is not None else ()
        return sel[0] if sel else None

    def pick_ware(self):
        i = self.ware_sel()
        if i is None or self.cur is None:
            return
        wv = self.records()[self.cur]["items"][i]
        self.w_item.set(wv["item"])
        self.w_price.set(MONEY.fmt(self.ware_price(wv)))

    def price_pct(self):
        try:
            return max(1, min(1000, int(self.w_pct.get())))
        except (ValueError, AttributeError):
            return None

    def default_price(self):
        """A ware just picked: its worth, at the shop's % (the % box)."""
        it = next((x for x in self.pr.items if x["name"] == self.w_item.get()), None)
        if it:
            pct = self.price_pct() or 100
            self.w_price.set(MONEY.fmt(min(65535, (SHOPS.value_of(it) * pct + 50) // 100)))

    def set_prices(self):
        """Every ware's price = its item's worth x the %: a starting point, each price can be
        changed after (Change) - the % is only kept for the next wares added."""
        if self.cur is None:
            return
        pct = self.price_pct()
        if pct is None:
            self.app.say("the % is a whole number: 100 is the items' worth, 150 half as much again", RED)
            return
        rec = self.records()[self.cur]
        wares = rec.get("items", [])
        if wares and not messagebox.askyesno(APP, "Set the price of all %d wares to %d%% of their worth?\n"
                                             "Prices you typed for this shop are replaced." % (len(wares), pct)):
            return
        items = {x["name"]: x for x in self.pr.items}
        top = 0
        for wv in wares:
            it = items.get(wv.get("item"))
            if it:
                p = (SHOPS.value_of(it) * pct + 50) // 100
                top = max(top, p)
                wv["price_d"] = min(65535, p)
                wv.pop("price", None)
        rec["price_pct"] = pct
        self.app.changed()
        self.show_wares(self.ware_sel())
        self.app.say("prices set to %d%% of worth%s - change any one with Change" %
                     (pct, " (some capped at £273 1s 3d)" if top > 65535 else ""), GREEN)

    def read_ware(self):
        name = self.w_item.get().strip()
        if not any(x["name"] == name for x in self.pr.items):
            self.app.say("choose an item from the list (make new ones in Edit items)", RED)
            return None
        try:
            price = MONEY.parse(self.w_price.get() or "0")
        except ValueError:
            self.app.say("write the price like  £2 5s 6d,  15s  or  6d  (a bare number is shillings)", RED)
            return None
        if not 0 <= price <= 65535:
            self.app.say("prices go up to £273 1s 3d", RED)
            return None
        return {"item": name, "price_d": price}

    def ware_price(self, wv):
        it = next((x for x in self.pr.items if x["name"] == wv.get("item")), {})
        return SHOPS.price_of(wv, it)

    def add_ware(self):
        if self.cur is None:
            return
        wv = self.read_ware()
        if wv:
            self.records()[self.cur].setdefault("items", []).append(wv)
            self.app.changed()
            self.show_wares(len(self.records()[self.cur]["items"]) - 1)

    def change_ware(self):
        i = self.ware_sel()
        wv = self.read_ware()
        if i is None or wv is None or self.cur is None:
            return
        self.records()[self.cur]["items"][i] = wv
        self.app.changed()
        self.show_wares(i)

    def remove_ware(self):
        i = self.ware_sel()
        if i is None or self.cur is None:
            return
        del self.records()[self.cur]["items"][i]
        self.app.changed()
        self.show_wares(min(i, len(self.records()[self.cur]["items"]) - 1))

    def move_ware(self, d):
        i = self.ware_sel()
        if i is None or self.cur is None:
            return
        wares = self.records()[self.cur]["items"]
        j = i + d
        if 0 <= j < len(wares):
            wares[i], wares[j] = wares[j], wares[i]
            self.app.changed()
            self.show_wares(j)

    def show_script(self):
        """The event script the shop becomes when the adventure is compiled."""
        if self.cur is None:
            return
        self.commit()
        from advstudio.shops import shop_script
        try:
            rec = self.records()[self.cur]
            pawns = [s for s in self.records() if s.get("kind") == "pawnbroker"]
            text = shop_script(rec, {it["name"].lower(): it for it in self.pr.items}, self.cur,
                               pawns.index(rec) + 1 if rec in pawns else 1)
        except KeyError as ex:
            self.app.say(str(ex.args[0]), RED)
            return
        messagebox.showinfo("The shop's script", text if len(text) < 3000 else text[:3000] + "\n...")

    def renamed(self, old, new):
        for m in self.pr.maps.values():
            for e in m.get("events", []):
                e["script"] = re.sub(r"(?im)^(\s*shop\s+)%s\s*$" % re.escape(old), lambda mm: mm.group(1) + new,
                                     e.get("script", ""))


# ============================================================================= maps
TEMPLATES = {
    "Text message": 'say "Write what the party sees here."\npause\n',
    "Question (yes / no)": 'say "Do you open the chest?"\nchoose "Yes" "No"\nif choice 1\n    say "It creaks open."\nend\n',
    "Combat": 'say "Monsters attack!"\nfight 2 Orc\nif won\n    say "The way is clear."\nend\n',
    "Treasure": 'say "You find a small chest."\ngive money £2 10s\ngive item Dagger\n',
    "Locked door (needs a key)": 'if not has Iron Key\n    say "The door is locked."\n    block\nend\n',
    "Teleporter": 'say "The floor glows and the room spins!"\nteleport 1 1 facing north\n',
    "Go to another map": 'say "Stairs lead down."\nchoose "Go down" "Stay"\nif choice 1\n    go to map MAPNAME 1 1 facing north\nend\n',
    "Inn (rest for money)": 'say "Supper and a bed is 2s 6d."\nchoose "Rent a room" "Leave"\nif choice 1\n    take money 2s 6d\n    if paid\n        feed party\n        rest\n        say "You sleep well."\n    else\n        say "Not enough money."\n    end\nend\n',
    "Temple (heal)": 'say "The priests tend your wounds."\nheal party\n',
    "Open a shop (from Edit shops)": 'shop SHOPNAME\n',
    "Shop (buy until they leave)": ('while money >= 0\n    clear\n    say "WEAPONS AND ARMOUR."\n'
                                    '    choose "Long Sword (15s)" "Chain Mail (£3 15s)" "Leave"\n'
                                    '    if choice 3\n        break\n    end\n'
                                    '    if choice 1\n        take money 15s\n        if paid\n            give item Long Sword\n'
                                    '            say "A fine blade."\n        else\n            say "You can\'t afford it."\n        end\n    end\n'
                                    '    if choice 2\n        take money £3 15s\n        if paid\n            give item Chain Mail\n'
                                    '            say "It will turn a blade."\n        else\n            say "You can\'t afford it."\n        end\n    end\n'
                                    '    pause\nend\nsay "Come again!"\n'),
    "Trap": 'say "Darts shoot from the walls!"\ndamage someone 1d6\n',
    "Riddle / password": 'ask "A voice: \'Speak the word.\'"\nif answer "FRIEND", "A FRIEND"\n    say "The door opens."\n'
                         'else\n    say "Silence."\n    block\nend\n',
    "Tavern tales": 'say "The common room is loud with talk."\nchoose "Hear the tales" "Leave"\nif choice 1\n'
                    '    rumour\nend\n',
    "Poison needle": 'say "A needle in the lock pricks a finger!"\nafflict someone poison\nsay "{who} feels the poison burn."\n',
    "Cure the sick": 'say "The brothers of the infirmary tend the sick."\nchoose "Pay for a cure (5s)" "Leave"\nif choice 1\n'
                     '    take money price Curing the sick\n    if paid\n        cure party\n        say "The sickness passes."\n'
                     '    end\nend\n',
    "Reputation check": 'if reputation <= Knave\n    say "The guard bars the way: \'Not your sort. Be off.\'"\n    block\nelse\n'
                        '    say "The guard nods you through."\nend\n',
    "Spinner": 'turn randomly\n',
    "Slide back": 'say "The floor is slick - you slide back!"\npush back 2\n',
    "Needs a light": 'if not party has light\n    say "It is pitch black. You need a light."\nend\n',
    "Quest: give the quest": 'if not flag quest_started\n    say "Please help us!"\n    set flag quest_started\nend\n',
    "Quest: check the quest": 'if flag quest_started\n    say "Have you found it yet?"\nend\n',
    "Counter (count visits)": 'counter visits + 1\nif counter visits >= 3\n    say "You have been here three times."\nend\n',
    "Random event": 'if chance 30\n    say "A cold wind blows."\nend\n',
    "Tavern (recruit / leave characters)": 'say "The Green Dragon is warm and noisy."\ntavern The Green Dragon\n',
    "Tavern: transfer in and out (characters arrive from other adventures)": 'say "Travellers from far away drink at the Red Lion."\ntavern The Red Lion transfer in and out\n',
    "Tavern: transfer out only (characters may leave for another adventure)": 'say "The last inn before the mountains."\ntavern The Last Inn transfer out\n',
    "Skill check: the strongest forces a door": 'say "A heavy door, its hinges rusted shut."\ncheck strength 22\nif passed\n    say "{who} heaves the door open."\nelse\n    say "{who} strains, but the door won\'t move."\n    block\nend\n',
    "Skill check: everyone dodges a trap": 'say "Click. Darts fly from the walls!"\ncheck dexterity 20 each\nif passed\n    say "Everyone ducks in time."\nelse\n    damage failed 1d6\n    say "{who} is hit!"\nend\n',
    "Skill check: the player picks who swims": 'say "The river is fast and cold. Someone must swim the rope across."\ncheck constitution 21 one\nif passed\n    say "{who} reaches the far bank."\nelse\n    damage who 1d4\n    say "{who} is swept against the rocks."\nend\n',
    "Graveyard (read the stones; dig up the fallen with a Shovel)": 'say "Old stones lean in the long grass."\ngraveyard\n',
    "Temple: raise the dead (for a fee)": 'choose "Raise the dead (£5)" "Leave"\nif choice 1\n    take money price Raise the dead\n    if paid\n        raise dead\n        say "The fallen breathe again."\n    end\nend\n',
    "Food: a meal / find rations": 'say "A farmer shares his bread and cheese."\nfeed party\ngive item Trail Rations\n',
    "Time: night / day": 'if hour >= 20\n    say "The gates are shut for the night."\n    block\nend\nif hour < 6\n    say "The gates are shut for the night."\n    block\nend\n',
    "Time: a long climb (hours pass)": 'say "The climb takes most of the day."\npass 6 hours\nif hungry\n    say "Your stomachs growl."\nend\n',
    "Loop: while": 'while not flag lever pulled\n    say "The door is shut. Pull the lever?"\n    choose "Pull" "Wait"\n'
                   '    if choice 1\n        set flag lever pulled\n    end\nend\nsay "The door grinds open."\n',
    "Loop: for": 'for wave from 1 to 3\n    say "Another wave of goblins!"\n    fight 2 Goblin\n    if not won\n        break\n    end\nend\n',
    "Loop: repeat": 'repeat 3\n    damage someone 1d4\nend\nsay "Three darts find their mark."\n',
    "Picture": 'picture guard\nsay "A guard blocks the way."\npause\n',
    "Win the game": 'say "You have won!"\npause\nwin game\n',
}


class MapScreen(Screen):
    title = "Maps & events"
    CELL = 30

    def __init__(self, parent, app):
        super().__init__(parent, app)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        # left: maps
        left = boxed(body, "Maps")
        left.pack(side="left", fill="y")
        self.maplb = listbox(left, width=18, height=10)
        self.maplb.pack(padx=4, pady=4)
        on_select(self.maplb, self.pick_map)
        for t, cmd in (("New dungeon", lambda: self.new_map("dungeon")), ("New overworld", lambda: self.new_map("overworld")),
                       ("Rename", self.rename_map), ("Duplicate", self.dup_map), ("Delete", self.del_map)):
            button(left, t, cmd).pack(fill="x", padx=4, pady=1)
        self.props = boxed(left, "Map")
        self.props.pack(fill="x", pady=6)
        # centre: canvas
        mid = tk.Frame(body, bg=BG)
        mid.pack(side="left", fill="both", expand=True, padx=6)
        self.tools = tk.Frame(mid, bg=BG)
        self.tools.pack(fill="x")
        cf = tk.Frame(mid, bg=BG)
        cf.pack(fill="both", expand=True)
        self.cv = tk.Canvas(cf, width=16 * self.CELL + 2, height=16 * self.CELL + 2, bg="#000020", highlightthickness=0,
                            scrollregion=(0, 0, 16 * self.CELL, 16 * self.CELL))
        sx = tk.Scrollbar(cf, orient="horizontal", command=self.cv.xview)
        sy = tk.Scrollbar(cf, orient="vertical", command=self.cv.yview)
        self.cv.configure(xscrollcommand=sx.set, yscrollcommand=sy.set)
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<Button-1>", self.click)
        self.cv.bind("<B1-Motion>", self.drag)
        self.cv.bind("<Button-3>", self.rclick)
        self.info = label(mid, "", fg=GREY, font=FONT_S, justify="left")
        self.info.pack(anchor="w")
        # right: events
        right = boxed(body, "Events")
        right.pack(side="left", fill="both")
        self.evlb = listbox(right, width=34, height=8)
        self.evlb.pack(padx=4, pady=4, fill="x")
        on_select(self.evlb, self.pick_event)
        r = tk.Frame(right, bg=BG)
        r.pack(fill="x")
        button(r, "New here", self.new_event).pack(side="left", padx=2)
        button(r, "Move here", self.move_event).pack(side="left", padx=2)
        button(r, "Delete", self.del_event).pack(side="left", padx=2)
        button(r, "Play from here", self.play_here).pack(side="left", padx=2)
        f = tk.Frame(right, bg=BG)
        f.pack(fill="x", padx=4, pady=2)
        self.ev_name, self.ev_trig, self.ev_once = tk.StringVar(), tk.StringVar(), tk.BooleanVar()
        label(f, "Name", font=FONT_S).grid(row=0, column=0, sticky="w")
        entry(f, self.ev_name, 22).grid(row=0, column=1, sticky="w")
        label(f, "Happens", font=FONT_S).grid(row=1, column=0, sticky="w")
        combo(f, ["step", "search", "both"], self.ev_trig, 8).grid(row=1, column=1, sticky="w")
        tk.Checkbutton(f, text="ONLY ONCE", variable=self.ev_once, bg=BG, fg=FG, selectcolor=PANEL,
                       activebackground=BG, font=FONT_S).grid(row=2, column=1, sticky="w")
        label(right, "WHAT HAPPENS (SCRIPT)", fg=CYAN, font=FONT_S).pack(anchor="w", padx=4)
        self.ev_msg = label(right, "", fg=GREY, font=FONT_S, wraplength=380, justify="left")
        self.txt = ScriptText(right, self.script_problem, self.ev_msg, width=46, height=16)
        self.txt.pack(padx=4, fill="both", expand=True)
        t = tk.Frame(right, bg=BG)
        t.pack(fill="x", pady=2)
        self.tpl = tk.StringVar(value=list(TEMPLATES)[0])
        combo(t, list(TEMPLATES), self.tpl, 22).pack(side="left", padx=2)
        button(t, "Insert", self.insert_template).pack(side="left", padx=2)
        button(t, "Check", self.check_script, fg=GREEN).pack(side="left", padx=2)
        button(t, "Help", self.script_help).pack(side="left", padx=2)
        t2 = tk.Frame(right, bg=BG)                     # a secret mark: pick the class and the word,
        t2.pack(fill="x", pady=2)                       # the studio picks the marks
        from advstudio import marks as MK
        label(t2, "SECRET MARK", font=FONT_S).pack(side="left", padx=2)
        self.mk_cls = tk.StringVar(value="thief")
        combo(t2, MK.CLASSES, self.mk_cls, 8).pack(side="left", padx=2)
        words = MK.words_of(self.pr.doc)
        self.mk_word = tk.StringVar(value=words[0] if words else "")
        wc = combo(t2, words, self.mk_word, 12)        # (the code wheel's words as they are now)
        wc.configure(postcommand=lambda: wc.configure(values=MK.words_of(self.pr.doc)))
        wc.pack(side="left", padx=2)
        button(t2, "Insert mark", self.insert_mark).pack(side="left", padx=2)
        self.ev_msg.pack(anchor="w", padx=4)
        self.mapname = None
        self.ev = None
        self.sel = (0, 0)
        self.tool = tk.StringVar(value="wall")
        self.paint = tk.IntVar(value=1)
        self._tile_ph = {}
        self.fill_maps()

    def goto(self, mapname, eid=None):
        """Show map mapname, and its event eid if given."""
        self.fill_maps(select=mapname)
        if eid is None:
            return
        for i, e in enumerate(self.m()["events"]):
            if e.get("id") == eid:
                self.evlb.selection_set(i)
                self.pick_event()
                break

    def script_help(self):
        """Every statement, condition and loop of the script language."""
        from advstudio import script as S
        doc = S.__doc__
        doc = doc[doc.index("Statements"):]
        messagebox.showinfo("Script language", doc)

    # ---------------------------------------------------------------- maps list
    def fill_maps(self, select=None):
        self.maplb.delete(0, "end")
        if getattr(self.maplb, "sel_state", None): self.maplb.sel_state["last"] = None
        names = self.pr.map_names()
        for n in names:
            m = self.pr.maps[n]
            self.maplb.insert("end", "%s%s" % (n, "" if m.get("type") == "dungeon" else " (overworld)"))
        if names:
            i = names.index(select) if select in names else 0
            self.maplb.selection_set(i)
            self.pick_map()

    def m(self):
        return self.pr.maps.get(self.mapname)

    def pick_map(self):
        self.commit()
        sel = self.maplb.curselection()
        if not sel:
            return
        self.mapname = self.pr.map_names()[sel[0]]
        self.ev = None
        self.build_tools()
        self.build_props()
        self.draw()
        self.fill_events()

    def new_map(self, kind):
        self.commit()
        n = 1
        while "%s %d" % ("Dungeon" if kind == "dungeon" else "Land", n) in self.pr.maps:
            n += 1
        name = "%s %d" % ("Dungeon" if kind == "dungeon" else "Land", n)
        walls = self.pr.list_art("walls")
        self.pr.maps[name] = P.new_dungeon(name, walls[0] if walls else "stone") if kind == "dungeon" else P.new_overworld(name)
        self.app.changed()
        self.fill_maps(name)

    def rename_map(self):
        if not self.mapname:
            return
        new = simple_ask(self, "New name for the map", self.mapname)
        if not new or new == self.mapname or new in self.pr.maps:
            return
        maps = {}
        for k, v in self.pr.maps.items():
            if k == self.mapname:
                v["name"] = new
                maps[new] = v
            else:
                maps[k] = v
        self.pr.maps = maps
        if self.pr.doc["start"].get("map") == self.mapname:
            self.pr.doc["start"]["map"] = new
        from advstudio import quests as Q
        Q.rename_map(self.pr.doc, self.mapname, new)                  # its tavern rumours go with it
        # scripts that name the map
        for mm in self.pr.maps.values():
            for e in mm["events"]:
                e["script"] = re.sub(r"(map\s+)%s(\s+\d)" % re.escape(self.mapname), r"\g<1>%s\2" % new, e["script"], flags=re.I)
        self.app.changed()
        self.fill_maps(new)

    def dup_map(self):
        if not self.mapname:
            return
        import copy
        n = self.mapname + " copy"
        self.pr.maps[n] = copy.deepcopy(self.m())
        self.pr.maps[n]["name"] = n
        self.app.changed()
        self.fill_maps(n)

    def del_map(self):
        if not self.mapname or len(self.pr.maps) < 2:
            return
        if messagebox.askyesno(APP, "Delete the map %s and its events?" % self.mapname):
            del self.pr.maps[self.mapname]
            self.mapname = None
            self.app.changed()
            self.fill_maps()

    # ---------------------------------------------------------------- tools & properties
    def build_tools(self):
        for w in self.tools.winfo_children():
            w.destroy()
        m = self.m()
        if m.get("type") == "dungeon":
            for t, v, col in (("Wall", "wall", FG), ("Door", "door", "#ffaa00"), ("Secret door", "secret", "#cc66ff"),
                              ("Open", "open", GREY)):
                tk.Radiobutton(self.tools, text=t.upper(), variable=self.tool, value=v, bg=BG, fg=col, selectcolor=PANEL,
                               font=FONT_S, activebackground=BG).pack(side="left")
            label(self.tools, "  CLICK A SQUARE'S EDGE TO DRAW, ITS MIDDLE TO SELECT", fg=GREY, font=FONT_S).pack(side="left")
            self.cv.config(scrollregion=(0, 0, 16 * self.CELL, 16 * self.CELL))
        else:
            label(self.tools, "TILE:", font=FONT_S).pack(side="left")
            tiles = self.pr.tiles()
            for idx in sorted(tiles):
                if tiles[idx][0] == "party" or idx >= 46:
                    continue
                name, rel = tiles[idx]
                im = self.pr.image(rel).convert("RGB").resize((24, 24), Image.NEAREST)
                ph = ImageTk.PhotoImage(im)
                self._tile_ph["b%d" % idx] = ph
                tk.Radiobutton(self.tools, image=ph, variable=self.paint, value=idx, indicatoron=False, bg=BG,
                               selectcolor=HI).pack(side="left", padx=1)
            label(self.tools, " LEFT: PAINT  RIGHT: SELECT", fg=GREY, font=FONT_S).pack(side="left")
            c = self.ocell()
            self.cv.config(scrollregion=(0, 0, m["width"] * c, m["height"] * c))

    def build_props(self):
        for w in self.props.winfo_children()[1:]:
            w.destroy()
        m = self.m()
        f = tk.Frame(self.props, bg=BG)
        f.pack(fill="x", padx=4, pady=2)
        self.pv = {}
        row = 0
        if m.get("type") == "dungeon":
            self.pv["wallset"] = tk.StringVar(value=m.get("wallset", ""))
            label(f, "Walls", font=FONT_S).grid(row=row, column=0, sticky="w")
            cb = combo(f, self.pr.list_art("walls"), self.pv["wallset"], 10)
            cb.grid(row=row, column=1, sticky="w")
            cb.bind("<<ComboboxSelected>>", lambda e: self.commit())
            row += 1
            self.pv["backdrop"] = tk.StringVar(value=m.get("backdrop", "") or "(none)")
            label(f, "Backdrop", font=FONT_S).grid(row=row, column=0, sticky="w")
            cb = combo(f, ["(none)"] + self.pr.list_art("backdrops"), self.pv["backdrop"], 10)
            cb.grid(row=row, column=1, sticky="w")
            cb.bind("<<ComboboxSelected>>", lambda e: self.commit())
            row += 1
            for k, t in (("ceiling", "Ceiling"), ("floor", "Floor")):
                self.pv[k] = tk.StringVar(value=str(m.get(k, 0 if k == "ceiling" else 1)))
                label(f, t, font=FONT_S).grid(row=row, column=0, sticky="w")
                combo(f, ["0", "1", "2", "3"], self.pv[k], 3).grid(row=row, column=1, sticky="w")
                row += 1
            self.pv["dark"] = tk.BooleanVar(value=bool(m.get("dark")))
            tk.Checkbutton(f, text="Pitch black (needs a light)", variable=self.pv["dark"], bg=BG, fg=FG,
                           selectcolor="#000040", activebackground=BG, font=FONT_S,
                           command=self.commit).grid(row=row, column=0, columnspan=2, sticky="w")
            row += 1
        else:
            self.pv["width"] = tk.StringVar(value=str(m["width"]))
            self.pv["height"] = tk.StringVar(value=str(m["height"]))
            label(f, "Size", font=FONT_S).grid(row=row, column=0, sticky="w")
            g = tk.Frame(f, bg=BG)
            g.grid(row=row, column=1, sticky="w")
            entry(g, self.pv["width"], 3).pack(side="left")
            label(g, "x", font=FONT_S).pack(side="left")
            entry(g, self.pv["height"], 3).pack(side="left")
            button(g, "Set", self.resize).pack(side="left", padx=2)
            row += 1
        # this map's fights: the floor they're on, and the obstacles on open ground
        icons = self.pr.list_art("icons")
        self.pv["cfloor"] = tk.StringVar(value=m.get("combat_floor") or "(adventure's)")
        self.pv["cobst"] = tk.StringVar(value=m.get("combat_obstacle") if m.get("combat_obstacle") is not None
                                        else "(adventure's)")
        for k, t, ch in (("cfloor", "Combat floor", ["(adventure's)"] + icons),
                         ("cobst", "Combat obstacles", ["(adventure's)", "(none)"] + icons)):
            label(f, t, font=FONT_S).grid(row=row, column=0, sticky="w")
            cb = combo(f, ch, self.pv[k], 10)
            cb.grid(row=row, column=1, sticky="w")
            cb.bind("<<ComboboxSelected>>", lambda e: self.commit())
            row += 1
        enc = m.get("encounters", {"chance": 0, "groups": []})
        self.pv["chance"] = tk.StringVar(value=str(enc.get("chance", 0)))
        label(f, "Random fights %", font=FONT_S).grid(row=row, column=0, sticky="w")
        entry(f, self.pv["chance"], 4).grid(row=row, column=1, sticky="w")
        row += 1
        label(f, "Monsters (name min-max)", font=FONT_S).grid(row=row, column=0, columnspan=2, sticky="w")
        self.enc_txt = tk.Text(self.props, width=22, height=4, bg="#000040", fg=FG, font=FONT_S, insertbackground=HI)
        self.enc_txt.pack(padx=4, pady=2)
        self.enc_txt.insert("1.0", "\n".join("%s %d-%d" % (g["monster"], g.get("min", 1), g.get("max", 1))
                                             for g in enc.get("groups", [])))
        button(self.props, "3D view from here", self.preview3d).pack(fill="x", padx=4, pady=2)

    def resize(self):
        m = self.m()
        try:
            w, h = max(11, min(64, int(self.pv["width"].get()))), max(11, min(64, int(self.pv["height"].get())))
        except ValueError:
            return
        if w * h > 4096:
            self.app.say("an overworld map has at most 4096 squares (64 x 64)", RED)
            return
        old = m["tiles"]
        m["tiles"] = [[old[y][x] if y < len(old) and x < len(old[0]) else 1 for x in range(w)] for y in range(h)]
        m["width"], m["height"] = w, h
        self.app.changed()
        self.build_tools()
        self.draw()

    # ---------------------------------------------------------------- drawing
    def ocell(self):
        m = self.m()
        return max(10, min(24, 560 // max(m["width"], m["height"])))

    def draw(self):
        cv = self.cv
        cv.delete("all")
        m = self.m()
        if not m:
            return
        start = self.pr.doc.get("start", {})
        if m.get("type") == "dungeon":
            c = self.CELL
            for y in range(16):
                for x in range(16):
                    x0, y0 = x * c, y * c
                    cv.create_rectangle(x0, y0, x0 + c, y0 + c, fill="#101040" if (x, y) != self.sel else "#404090",
                                        outline="#202060")
                    v = m["walls"][y][x]
                    for k, (a, b, d, e) in enumerate(((0, 0, 1, 0), (1, 0, 1, 1), (0, 1, 1, 1), (0, 0, 0, 1))):
                        w = (v >> (2 * k)) & 3
                        if w:
                            col = {1: "#ffffff", 2: "#ffaa00", 3: "#cc66ff"}[w]
                            cv.create_line(x0 + a * c, y0 + b * c, x0 + d * c, y0 + e * c, fill=col, width=3 if w == 1 else 4)
        else:
            c = self.ocell()
            tiles = self.pr.tiles()
            cache = {}
            for idx, (name, rel) in tiles.items():
                cache[idx] = ImageTk.PhotoImage(self.pr.image(rel).convert("RGB").resize((c, c), Image.NEAREST))
            self._tile_ph["map"] = cache
            for y in range(m["height"]):
                for x in range(m["width"]):
                    t = m["tiles"][y][x]
                    if t in cache:
                        cv.create_image(x * c, y * c, image=cache[t], anchor="nw")
            sx, sy = self.sel
            cv.create_rectangle(sx * c, sy * c, sx * c + c, sy * c + c, outline=HI, width=2)
        for e in m["events"]:
            x0, y0 = e["x"] * c, e["y"] * c
            cv.create_rectangle(x0 + 4, y0 + 4, x0 + c - 4, y0 + c - 4, outline=RED if e is not self.ev else HI, width=2)
            cv.create_text(x0 + c // 2, y0 + c // 2, text=str(e["id"]), fill=HI, font=("Courier New", 8, "bold"))
        if start.get("map") == self.mapname:
            x0, y0 = start["x"] * c, start["y"] * c
            cv.create_text(x0 + c // 2, y0 + c - 6, text="START", fill=GREEN, font=("Courier New", 7, "bold"))
        self.info.config(text="SQUARE %d,%d   %s" % (self.sel[0], self.sel[1], self.square_text()))

    def square_text(self):
        m = self.m()
        evs = [e["name"] for e in m["events"] if (e["x"], e["y"]) == self.sel]
        return ("EVENTS: " + ", ".join(evs)) if evs else ""

    # ---------------------------------------------------------------- mouse
    def where(self, ev):
        return self.cv.canvasx(ev.x), self.cv.canvasy(ev.y)

    def click(self, ev):
        m = self.m()
        if not m:
            return
        px, py = self.where(ev)
        if m.get("type") == "dungeon":
            c = self.CELL
            x, y = int(px // c), int(py // c)
            if not (0 <= x < 16 and 0 <= y < 16):
                return
            fx, fy = px - x * c, py - y * c
            edge = None
            d = min(fx, fy, c - fx, c - fy)
            if d < c * 0.25:
                edge = "W" if d == fx else "N" if d == fy else "E" if d == c - fx else "S"
            if edge:
                self.set_edge(x, y, edge)
            else:
                self.sel = (x, y)
            self.draw()
        else:
            self.paint_at(px, py)

    def drag(self, ev):
        m = self.m()
        if m and m.get("type") != "dungeon":
            self.paint_at(*self.where(ev))

    def rclick(self, ev):
        m = self.m()
        if not m:
            return
        px, py = self.where(ev)
        c = self.CELL if m.get("type") == "dungeon" else self.ocell()
        x, y = int(px // c), int(py // c)
        if 0 <= x < m.get("width", 16) and 0 <= y < m.get("height", 16):
            self.sel = (x, y)
            self.draw()

    def paint_at(self, px, py):
        m = self.m()
        c = self.ocell()
        x, y = int(px // c), int(py // c)
        if 0 <= x < m["width"] and 0 <= y < m["height"] and m["tiles"][y][x] != self.paint.get():
            m["tiles"][y][x] = self.paint.get()
            self.app.changed()
            self.draw()

    def set_edge(self, x, y, d):
        from advstudio.sample import set_wall
        v = {"wall": 1, "door": 2, "secret": 3, "open": 0}[self.tool.get()]
        m = self.m()
        k = "NESW".index(d)
        cur = (m["walls"][y][x] >> (2 * k)) & 3
        if cur == v and v:
            v = 0                          # clicking the same kind again removes it
        set_wall(m, x, y, d, v)
        self.app.changed()

    # ---------------------------------------------------------------- events
    def fill_events(self):
        self.evlb.delete(0, "end")
        if getattr(self.evlb, "sel_state", None): self.evlb.sel_state["last"] = None
        m = self.m()
        for e in m["events"]:
            self.evlb.insert("end", "%2d %-18s %2d,%-2d %s" % (e["id"], e["name"][:18], e["x"], e["y"],
                                                              "*" if e.get("once") else ""))
        self.show_event()

    def pick_event(self):
        self.commit_event()
        sel = self.evlb.curselection()
        if not sel:
            return
        self.ev = self.m()["events"][sel[0]]
        self.sel = (self.ev["x"], self.ev["y"])
        self.show_event()
        self.draw()

    def show_event(self):
        e = self.ev
        self.txt.delete("1.0", "end")
        if e is None:
            self.ev_name.set("")
            self.ev_msg.config(text="SELECT AN EVENT, OR A SQUARE AND 'NEW HERE'.")
            return
        self.ev_name.set(e["name"])
        self.ev_trig.set(e.get("trigger", "step"))
        self.ev_once.set(bool(e.get("once")))
        self.txt.set(e.get("script", ""))
        try:
            from advstudio import quests as Q
            qe = Q.quest_events(self.pr.doc, self.mapname, e.get("id"))
            if qe and not self.txt.problem:
                self.ev_msg.config(text="QUESTS: " + "; ".join("%s %s" % x for x in qe).upper(), fg=CYAN)
        except Exception:
            pass

    def commit_event(self):
        e = self.ev
        if e is None:
            return
        new = {"name": self.ev_name.get().strip() or "Event", "trigger": self.ev_trig.get() or "step",
               "once": bool(self.ev_once.get()), "script": self.txt.get("1.0", "end-1c")}
        if any(e.get(k) != v for k, v in new.items()):
            e.update(new)
            self.app.changed()

    def play_here(self):
        """Compile, start a new game and put the party on the selected square of this map."""
        self.commit_event()
        name, (x, y) = self.mapname, self.sel
        self.app.show(BuildScreen)
        self.app.screen.play(start=(name, x, y))

    def new_event(self):
        self.commit_event()
        m = self.m()
        eid = max([e["id"] for e in m["events"]] + [0]) + 1
        e = {"id": eid, "name": "Event %d" % eid, "x": self.sel[0], "y": self.sel[1], "trigger": "step",
             "once": False, "script": TEMPLATES["Text message"]}
        m["events"].append(e)
        self.ev = e
        self.app.changed()
        self.fill_events()
        self.draw()

    def move_event(self):
        if self.ev:
            self.ev["x"], self.ev["y"] = self.sel
            self.app.changed()
            self.fill_events()
            self.draw()

    def del_event(self):
        if self.ev and messagebox.askyesno(APP, "Delete the event %s?" % self.ev["name"]):
            self.m()["events"].remove(self.ev)
            self.ev = None
            self.app.changed()
            self.fill_events()
            self.draw()

    def insert_template(self):
        t = TEMPLATES.get(self.tpl.get())
        if t:
            shops = self.pr.doc.get("shops", [])
            if "SHOPNAME" in t:
                if not shops:
                    self.ev_msg.config(text="MAKE A SHOP FIRST: MAIN MENU -> EDIT SHOPS", fg=RED)
                    return
                t = t.replace("SHOPNAME", shops[0]["name"])
            if "MAPNAME" in t:
                t = t.replace("MAPNAME", self.pr.map_names()[0] if self.pr.map_names() else "MAPNAME")
            self.txt.insert("insert", t)
            self.txt.refresh()

    def insert_mark(self):
        """{mark CLASS WORD} at the cursor - inside the text being said if the cursor is in one,
        else as a say line of its own.  The game shows the pair of marks that spells the word to
        that class (or, with nobody of the class in the party, a pair that spells nothing)."""
        from advstudio import marks as MK
        c, w = self.mk_cls.get(), " ".join(self.mk_word.get().upper().split())
        if c not in MK.CLASSES or w not in MK.words_of(self.pr.doc):
            self.ev_msg.config(text="PICK A CLASS AND ONE OF THE CODE WHEEL'S WORDS "
                                    "(MAIN MENU -> EDIT SECRET MARKS & CODE WHEEL)", fg=RED)
            return
        token = "{mark %s %s}" % (c, w)
        before = self.txt.get("insert linestart", "insert")
        line = self.txt.get("insert linestart", "insert lineend")
        if before.count('"') % 2 == 1:                  # in the middle of a text: just the mark
            self.txt.insert("insert", token)
        else:                                           # else a line of its own, indented alike
            indent = line[:len(line) - len(line.lstrip())]
            if line.strip():
                self.txt.insert("insert lineend", "\n")
                self.txt.mark_set("insert", "insert lineend +1c")
                self.txt.insert("insert", indent)
            self.txt.insert("insert", 'say "%s"' % token)
        self.txt.refresh()
        i, j = MK.pair_for(self.pr.doc, c, w)
        self.ev_msg.config(text="THE PLAYER WILL SEE THE MARKS  %s %s  (A %s READS %s)" % (
            MK.SLOT_CHARS[i], MK.SLOT_CHARS[j], c.upper(), w), fg=GREEN)

    def script_problem(self, text):
        from advstudio.build import Names
        problems = S.check(text, Names(self.pr))
        return problems[0] if problems else None

    def check_script(self):
        from advstudio.build import Names
        self.txt.refresh()
        problems = S.check(self.txt.get("1.0", "end-1c"), Names(self.pr))
        if problems:
            line, msg = problems[0]
            self.ev_msg.config(text="LINE %d: %s" % (line, msg), fg=RED)
        else:
            self.ev_msg.config(text="THE SCRIPT IS FINE.", fg=GREEN)
        return problems

    # ---------------------------------------------------------------- 3D preview
    def preview3d(self):
        m = self.m()
        if m.get("type") != "dungeon":
            self.app.say("the 3D view is for dungeon maps", GREY)
            return
        win = tk.Toplevel(self)
        win.configure(bg=BG)
        win.title("3D view from %d,%d" % self.sel)
        cv = tk.Canvas(win, width=88 * 4, height=88 * 4, bg="black", highlightthickness=0)
        cv.pack(padx=8, pady=8)
        face = tk.IntVar(value=0)

        def redraw():
            im = view_image(self.pr, m, self.sel[0], self.sel[1], face.get()).resize((352, 352), Image.NEAREST)
            win._ph = ImageTk.PhotoImage(im)
            cv.delete("all")
            cv.create_image(0, 0, image=win._ph, anchor="nw")
        r = tk.Frame(win, bg=BG)
        r.pack()
        for i, d in enumerate("NESW"):
            tk.Radiobutton(r, text=d, variable=face, value=i, command=redraw, bg=BG, fg=FG, selectcolor=PANEL,
                           font=FONT).pack(side="left")
        redraw()

    # ---------------------------------------------------------------- commit
    def commit(self):
        if not self.mapname or self.m() is None:
            return
        self.commit_event()
        m = self.m()
        pv = getattr(self, "pv", {})
        try:
            if m.get("type") == "dungeon" and pv:
                for k in ("wallset",):
                    if pv[k].get() and m.get(k) != pv[k].get():
                        m[k] = pv[k].get()
                        self.app.changed()
                if "dark" in pv and bool(m.get("dark")) != pv["dark"].get():
                    m["dark"] = pv["dark"].get()
                    self.app.changed()
                bd = pv["backdrop"].get()
                bd = "" if bd == "(none)" else bd
                if m.get("backdrop", "") != bd:
                    m["backdrop"] = bd
                    self.app.changed()
                for k in ("ceiling", "floor"):
                    v = int(pv[k].get())
                    if m.get(k) != v:
                        m[k] = v
                        self.app.changed()
            if pv and "cfloor" in pv:
                cf = pv["cfloor"].get()
                cf = "" if cf == "(adventure's)" else cf
                if (m.get("combat_floor") or "") != cf:
                    m["combat_floor"] = cf
                    self.app.changed()
                co = pv["cobst"].get()
                co = None if co == "(adventure's)" else ("" if co == "(none)" else co)
                if m.get("combat_obstacle") != co:
                    if co is None:
                        m.pop("combat_obstacle", None)
                    else:
                        m["combat_obstacle"] = co
                    self.app.changed()
            if pv:
                chance = max(0, min(100, int(pv["chance"].get() or 0)))
                groups = []
                for line in self.enc_txt.get("1.0", "end-1c").splitlines():
                    mm = re.match(r"\s*(.+?)\s+(\d+)\s*-\s*(\d+)\s*$", line)
                    if mm:
                        groups.append({"monster": mm.group(1), "min": int(mm.group(2)), "max": int(mm.group(3))})
                    elif line.strip():
                        groups.append({"monster": line.strip(), "min": 1, "max": 1})
                enc = {"chance": chance, "groups": groups[:4]}
                if m.get("encounters") != enc:
                    m["encounters"] = enc
                    self.app.changed()
        except (ValueError, KeyError):
            pass


def view_image(pr, m, x, y, face):
    """The 3D view the C64 will show from square x,y (for the editor's preview): the backdrop,
    then the walls, in the wall set's colours with one colour of its own per character cell."""
    ws = m.get("wallset", "stone")
    from advstudio.cartart import wall_pack, pieces_view
    pack = wall_pack(pr, ws)
    if pack:
        return pieces_view(pack, m, x, y, face)
    wall = G._grid(pr.image("art/walls/%s/wall.png" % ws), (88, 88))
    door = G._grid(pr.image("art/walls/%s/door.png" % ws), (88, 88))
    bd = m.get("backdrop", "")
    back = G._grid(pr.image("art/backdrops/%s.png" % bd), (88, 88)) if bd and bd in pr.list_art("backdrops") else None
    mc1, mc2, cell = G.pick_colours([wall, door] + ([back] if back else []))
    shared = (0, mc1, mc2)
    if back:
        grid = [row[:] for row in back]
    else:
        cols = (0, mc1, mc2, cell)
        grid = [[cols[m.get("ceiling", 0) if yy < 44 else m.get("floor", 1)] for _ in range(88)] for yy in range(88)]
    fx, fy, rx, ry = G.FACINGS[face]
    for lx, d, side in G.view_slots():
        sx, sy = x + d * fx + lx * rx, y + d * fy + lx * ry
        if not (0 <= sx < 16 and 0 <= sy < 16):
            continue
        wdir = face if side == 0 else (face + 3) % 4 if side == 1 else (face + 1) % 4
        v = (m["walls"][sy][sx] >> (2 * wdir)) & 3
        if not v:
            continue
        g = G.render_slot(door if v == 2 and d < 3 else wall, lx, d, side)
        for yy in range(88):
            row = g[yy]
            for xx in range(88):
                if row[xx] is not None:
                    grid[yy][xx] = row[xx]
    cells = G.grid_cells(grid, shared, 11, 11)
    return G.cells_image(cells, shared, 11, 11)


def simple_ask(parent, prompt, value=""):
    win = tk.Toplevel(parent)
    win.configure(bg=BG)
    win.title(APP)
    label(win, prompt.upper(), font=FONT_S).pack(padx=10, pady=6)
    v = tk.StringVar(value=value)
    e = entry(win, v, 30)
    e.pack(padx=10)
    out = []

    def ok(_e=None):
        out.append(v.get().strip())
        win.destroy()
    e.bind("<Return>", ok)
    button(win, "OK", ok).pack(pady=6)
    win.transient(parent)
    win.grab_set()
    parent.wait_window(win)
    return out[0] if out else None


# ============================================================================= art
ART_KINDS = {"pictures": ((88, 88), True, "Pictures for events (88 x 88, multicolour)"),
             "walls": ((88, 88), True, "Wall sets: the wall and the door (88 x 88, multicolour)"),
             "backdrops": ((88, 88), True, "Backdrops: sky or ceiling above, ground or floor below (88 x 88)"),
             "tiles": ((16, 16), True, "Overworld tiles (16 x 16, multicolour); 0-44, 45 = the party"),
             "icons": ((24, 24), True, "Combat icons (24 x 24, multicolour, 3 colours per 8 x 8 cell, black = see-through)"),
             "font": ((128, 32), False, "The font: 64 characters of 8 x 8 (hires)"),
             "combatfont": ((128, 32), True, "The combat font: 64 characters, pixels two wide (black and white)"),
             "splash": ((320, 200), True, "Boot splash: the whole screen while the game loads (320 x 200, "
                                          "multicolour bitmap: black and 3 colours per 8 x 8 cell). Choose it in "
                                          "Adventure settings; Import PNG suits it best")}


class ArtScreen(Screen):
    title = "Art"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = boxed(body, "Artwork")
        left.pack(side="left", fill="y")
        self.kind = tk.StringVar(value="pictures")
        for k in ART_KINDS:
            tk.Radiobutton(left, text=k.upper(), variable=self.kind, value=k, command=self.fill, bg=BG, fg=FG,
                           selectcolor=PANEL, font=FONT_S, activebackground=BG).pack(anchor="w", padx=4)
        self.lb = listbox(left, width=20, height=14)
        self.lb.pack(padx=4, pady=4)
        on_select(self.lb, self.pick)
        for t, cmd in (("New", self.new), ("Rename", self.rename), ("Delete", self.delete),
                       ("Import PNG...", self.import_png), ("Export PNG...", self.export_png),
                       ("From cartridge...", self.import_cart)):
            button(left, t, cmd).pack(fill="x", padx=4, pady=1)
        self.blocked = tk.BooleanVar()
        self.blk = tk.Checkbutton(left, text="PARTY CAN'T WALK HERE", variable=self.blocked, command=self.set_blocked,
                                  bg=BG, fg=FG, selectcolor=PANEL, font=FONT_S, activebackground=BG)
        mid = tk.Frame(body, bg=BG)
        mid.pack(side="left", fill="both", expand=True, padx=6)
        self.hint = label(mid, "", fg=GREY, font=FONT_S)
        self.hint.pack(anchor="w")
        tl = tk.Frame(mid, bg=BG)
        tl.pack(fill="x")
        self.toolv = tk.StringVar(value="pen")
        for t in ("pen", "fill", "line", "box", "pick"):
            tk.Radiobutton(tl, text=t.upper(), variable=self.toolv, value=t, bg=BG, fg=FG, selectcolor=PANEL,
                           font=FONT_S, activebackground=BG).pack(side="left")
        button(tl, "Undo", self.undo).pack(side="left", padx=6)
        self.part = tk.StringVar(value="wall")
        self.partw = tk.Frame(tl, bg=BG)
        self.partw.pack(side="left", padx=6)
        for t in ("wall", "door"):
            tk.Radiobutton(self.partw, text=t.upper(), variable=self.part, value=t, command=self.pick, bg=BG, fg=HI,
                           selectcolor=PANEL, font=FONT_S, activebackground=BG).pack(side="left")
        self.cv = tk.Canvas(mid, width=528, height=528, bg="#000020", highlightthickness=0)
        self.cv.pack(pady=4)
        self.cv.bind("<Button-1>", lambda e: self.press(e, 0))
        self.cv.bind("<B1-Motion>", lambda e: self.move(e, 0))
        self.cv.bind("<ButtonRelease-1>", lambda e: self.release(e, 0))
        self.cv.bind("<Button-3>", lambda e: self.press(e, 1))
        self.cv.bind("<B3-Motion>", lambda e: self.move(e, 1))
        self.cv.bind("<ButtonRelease-3>", lambda e: self.release(e, 1))
        pal = tk.Frame(mid, bg=BG)
        pal.pack()
        self.colours = [1, 0]
        self.swatch = []
        for i, c in enumerate(PAL):
            b = tk.Label(pal, bg=c, width=3, height=1, relief="raised", bd=2)
            b.grid(row=0, column=i, padx=1)
            b.bind("<Button-1>", lambda e, i=i: self.set_colour(0, i))
            b.bind("<Button-3>", lambda e, i=i: self.set_colour(1, i))
            self.__dict__.setdefault("swatch_list", []).append(b)
        self.swatches = pal.grid_slaves() if hasattr(pal, "grid_slaves") else []
        self.pal = pal
        self.cur_lbl = label(mid, "", fg=GREY, font=FONT_S)
        self.cur_lbl.pack()
        # the C64's colour rules while drawing
        rules = tk.Frame(mid, bg=BG)
        rules.pack(fill="x", pady=2)
        label(rules, "SHARED:", font=FONT_S).pack(side="left")
        self.sh_lbl = [tk.Label(rules, bg="black", width=3, relief="sunken", bd=2) for _ in range(2)]
        for k, w in enumerate(self.sh_lbl):
            w.pack(side="left", padx=1)
            w.bind("<Button-1>", lambda e, k=k: self.pin_shared(k))
        self.sh_state = label(rules, "", fg=GREY, font=FONT_S)
        self.sh_state.pack(side="left", padx=4)
        button(rules, "Auto", self.unpin_shared).pack(side="left")
        label(rules, "  ON A CLASH:", font=FONT_S).pack(side="left")
        self.clash_mode = tk.StringVar(value="refuse")
        for t, v in (("REFUSE", "refuse"), ("RECOLOUR CELL", "recolour")):
            tk.Radiobutton(rules, text=t, variable=self.clash_mode, value=v, bg=BG, fg=FG, selectcolor=PANEL,
                           font=FONT_S, activebackground=BG).pack(side="left")
        rules2 = tk.Frame(mid, bg=BG)
        rules2.pack(fill="x")
        self.show_clash = tk.BooleanVar(value=True)
        tk.Checkbutton(rules2, text="SHOW CLASHES", variable=self.show_clash, command=self.redraw, bg=BG, fg=FG,
                       selectcolor=PANEL, font=FONT_S, activebackground=BG).pack(side="left")
        button(rules2, "Make it C64-legal", self.make_legal).pack(side="left", padx=6)
        self.clash_lbl = label(rules2, "", fg=GREY, font=FONT_S)
        self.clash_lbl.pack(side="left", padx=4)
        self.shared = (0, 0, 0)
        right = boxed(body, "On the C64")
        right.pack(side="left", fill="y")
        self.c64 = tk.Canvas(right, width=264, height=264, bg="black", highlightthickness=0)
        self.c64.pack(padx=6, pady=6)
        label(right, "HOW IT WILL LOOK AFTER\nCONVERSION (4 COLOURS\nPER CHARACTER CELL).", fg=GREY, font=FONT_S,
              justify="left").pack(padx=6)
        self.name = None
        self.img = None
        self.undo_stack = []
        self.set_colour(0, 1)
        self.fill()

    # ---------------------------------------------------------------- lists
    # ---------------------------------------------------------------- the C64's colour rules
    def rule(self):
        k = self.kind.get()
        if k == "tiles" and self.name and self.name.endswith("_party"):
            return "sprite"
        return G.RULES.get(k, "char")

    def shared_key(self):
        k = self.kind.get()
        if k == "tiles":
            return "tiles"
        if k in ("pictures", "walls") and self.name:
            return "%s/%s" % (k, self.name)
        return None

    def work_out_shared(self):
        """The two colours this picture shares with its set: pinned, or as the compiler will choose."""
        if self.rule() != "char" or self.img is None:
            self.shared = (0, 0, 0)
        else:
            key = self.shared_key()
            pin = self.pr.doc.get("shared_colours", {}).get(key) if key else None
            if pin:
                self.shared = (0, pin[0], pin[1])
            else:
                size = self.size()
                group = [G._grid(self.img, size)]
                k = self.kind.get()
                try:
                    if k == "walls":
                        other = "door" if self.part.get() == "wall" else "wall"
                        group.append(G._grid(self.pr.image("art/walls/%s/%s.png" % (self.name, other)), size))
                    elif k == "tiles":
                        for n in self.pr.list_art("tiles"):
                            if n != self.name and not n.endswith("_party"):
                                group.append(G._grid(self.pr.image("art/tiles/%s.png" % n), size))
                except Exception:
                    pass
                mc1, mc2, _c = G.pick_colours(group)
                self.shared = (0, mc1, mc2)
        self.show_shared()

    def show_shared(self):
        rule = self.rule()
        key = self.shared_key()
        pinned = bool(key and self.pr.doc.get("shared_colours", {}).get(key))
        for k, w in enumerate(self.sh_lbl):
            w.config(bg=PAL[self.shared[k + 1]] if rule == "char" else BG)
        self.sh_state.config(text=("PINNED" if pinned else "AUTO") if rule == "char" else
                             {"bitmap": "ANY 3 COLOURS PER CELL", "sprite": "WHITE, GREY + 1 COLOUR",
                              "hires": "BLACK AND WHITE"}.get(rule, ""))
        # colours that can't go anywhere in this kind of art are crossed out
        for i, sw in enumerate(self.__dict__.get("swatch_list", [])):
            bad = (rule == "char" and i > 7 and i not in self.shared) or (rule == "hires" and i > 1)
            sw.config(text="X" if bad else "", fg="black" if i in (1, 7, 13, 15, 3, 10, 12) else "white")

    def pin_shared(self, k):
        """Click a shared colour: it becomes the left pen colour, and the pair is pinned."""
        key = self.shared_key()
        if self.rule() != "char" or not key:
            return
        sh = list(self.shared[1:])
        sh[k] = self.colours[0]
        self.pr.doc.setdefault("shared_colours", {})[key] = sh
        self.app.changed()
        self.work_out_shared()
        self.redraw()

    def unpin_shared(self):
        key = self.shared_key()
        if key and self.pr.doc.get("shared_colours", {}).pop(key, None) is not None:
            self.app.changed()
        self.work_out_shared()
        self.redraw()

    def make_legal(self):
        if self.img is None:
            return
        self.push_undo()
        self.img = G.legal(self.img, self.rule(), self.shared)
        self.store()
        self.redraw()
        self.app.say("every cell now keeps to the C64's colour rules (undo brings the old one back)", GREEN)

    def allowed(self, x, y, col):
        """Paint col at x,y?  Keeps to the rules: refuses, or recolours the cell, as chosen."""
        if not (0 <= x < self.img.width and 0 <= y < self.img.height):
            return False
        ok = G.may_paint(self.img, self.rule(), self.shared, x, y, col)
        if ok[0]:
            return True
        if self.clash_mode.get() == "recolour" and not (self.rule() == "char" and col > 7) and self.rule() != "hires":
            own = ok[2]
            rgb = G.PALETTE[col] + (255,)
            if self.rule() == "sprite":
                box = (0, 0, self.img.width, self.img.height)
                victims = set(own)
            else:
                bx, by = x - x % 8, y - y % 8
                box = (bx, by, min(bx + 8, self.img.width), min(by + 8, self.img.height))
                if self.rule() == "char":
                    victims = set(own)
                else:                                   # bitmap: the cell's least used colour
                    from collections import Counter
                    cnt = Counter(G.nearest(self.img.getpixel((xx, yy))[:3])
                                  for yy in range(box[1], box[3]) for xx in range(box[0], box[2])
                                  if self.img.getpixel((xx, yy))[3] >= 128)
                    victims = {min(own, key=lambda c: cnt.get(c, 0))}
            for yy in range(box[1], box[3]):
                for xx in range(box[0], box[2]):
                    p = self.img.getpixel((xx, yy))
                    if p[3] >= 128 and G.nearest(p[:3]) in victims:
                        self.img.putpixel((xx, yy), rgb)
            return True
        if not self.__dict__.get("_told"):
            self.app.say("can't paint %s there: %s" % (G.NAMES[col], ok[1]), RED)
            self._told = True
        return False

    def rel(self, name=None):
        name = name or self.name
        k = self.kind.get()
        if k == "font":
            return "art/font.png"
        if k == "combatfont":
            return "art/font_mc.png"
        if k == "walls":
            return "art/walls/%s/%s.png" % (name, self.part.get())
        return "art/%s/%s.png" % (k, name)

    def fill(self):
        k = self.kind.get()
        self.lb.delete(0, "end")
        if getattr(self.lb, "sel_state", None): self.lb.sel_state["last"] = None
        names = [k] if k in ("font", "combatfont") else self.pr.list_art(k)
        for n in names:
            self.lb.insert("end", n)
        self.hint.config(text=ART_KINDS[k][2].upper())
        if k == "walls":
            self.partw.pack(side="left", padx=6)
        else:
            self.partw.pack_forget()
        if k == "tiles":
            self.blk.pack(anchor="w", padx=4)
        else:
            self.blk.pack_forget()
        if names:
            self.lb.selection_set(0)
            self.pick()

    def pick(self):
        sel = self.lb.curselection()
        if not sel:
            return
        self.name = self.lb.get(sel[0]) if hasattr(self.lb, "get") and self.lb.get(sel[0]) else \
            ([self.kind.get()] if self.kind.get() in ("font", "combatfont") else self.pr.list_art(self.kind.get()))[sel[0]]
        try:
            self.img = self.pr.image(self.rel()).convert("RGBA")
        except Exception as ex:
            self.app.say("can't open %s: %s" % (self.rel(), ex), RED)
            return
        self.undo_stack = []
        if self.kind.get() == "tiles":
            m = re.match(r"(\d+)_", self.name)
            self.blocked.set(bool(m) and self.pr.tile_blocked(int(m.group(1))))
        self.show_pack()
        self.work_out_shared()
        self.redraw()

    def show_pack(self):
        """For a wall set taken from a Gold Box game: choose which of its wall types is the wall and
        which the door (the game's own pieces are used as they are)."""
        if self.__dict__.get("packw") is not None:
            self.packw.destroy()
        self.packw = tk.Frame(self.partw.master, bg=BG)
        from advstudio.cartart import wall_pack
        pack = wall_pack(self.pr, self.name) if self.kind.get() == "walls" and self.name else None
        if not pack:
            self.packw.pack_forget()
            return
        types = sorted(pack["types"], key=int)
        self.wt = tk.StringVar(value=str(pack.get("wall_type", 1)))
        self.dt = tk.StringVar(value=str(pack.get("door_type", 2)))
        label(self.packw, "GAME WALLS - WALL TYPE", font=FONT_S).pack(side="left")
        combo(self.packw, types, self.wt, 3).pack(side="left")
        label(self.packw, "DOOR TYPE", font=FONT_S).pack(side="left", padx=(6, 0))
        combo(self.packw, types, self.dt, 3).pack(side="left")
        button(self.packw, "Use", self.set_pack_types).pack(side="left", padx=4)
        self.packw.pack(side="left", padx=6)

    def set_pack_types(self):
        import json
        path = self.pr.p("art", "walls", self.name, "goldbox.json")
        pack = json.load(open(path))
        pack["wall_type"], pack["door_type"] = int(self.wt.get()), int(self.dt.get())
        json.dump(pack, open(path, "w"))
        d = self.pr.p("art", "walls", self.name)
        for part, t in (("wall", pack["wall_type"]), ("door", pack["door_type"])):
            src = os.path.join(d, "type%d.png" % t)
            if os.path.exists(src):
                self.pr.set_image("art/walls/%s/%s.png" % (self.name, part), Image.open(src).convert("RGBA"))
        self.app.changed()
        self.pick()

    def size(self):
        return ART_KINDS[self.kind.get()][0]

    def mc(self):
        return ART_KINDS[self.kind.get()][1]

    # ---------------------------------------------------------------- drawing
    def zoom(self):
        w, h = self.size()
        return max(1, min(512 // w, 512 // h))

    def redraw(self):
        if self.img is None:
            return
        z = self.zoom()
        big = self.img.convert("RGB").resize((self.img.width * z, self.img.height * z), Image.NEAREST)
        if z >= 4:
            d = ImageDraw.Draw(big)
            step = 2 if self.mc() else 1
            for x in range(0, self.img.width + 1, step):
                d.line((x * z, 0, x * z, big.height), fill=(20, 20, 60) if x % 8 else (60, 60, 140))
            for y in range(0, self.img.height + 1):
                d.line((0, y * z, big.width, y * z), fill=(20, 20, 60) if y % 8 else (60, 60, 140))
        bad = G.clashes(self.img, self.rule(), self.shared) if self.img is not None else []
        if self.show_clash.get() and bad:
            d = ImageDraw.Draw(big)
            for cx, cy, _why in bad:
                d.rectangle((cx * 8 * z, cy * 8 * z, (cx + 1) * 8 * z - 1, (cy + 1) * 8 * z - 1), outline=(255, 40, 40), width=2)
        self.clash_lbl.config(text=("%d CELL%s BREAK THE RULES - %s" % (len(bad), "S" if len(bad) > 1 else "", bad[0][2].upper()))
                              if bad else "KEEPS TO THE C64'S RULES", fg=RED if bad else GREEN)
        self._ph = ImageTk.PhotoImage(big)
        self.cv.delete("all")
        self.cv.create_image(0, 0, image=self._ph, anchor="nw")
        self.c64_preview()

    def c64_preview(self):
        """Show the picture as the C64 will: per 8 x 8 cell the background, two colours shared by the
        whole set (wall set, all tiles, all icons) and one colour (0-7) of the cell's own."""
        k = self.kind.get()
        try:
            if k in ("font", "combatfont"):
                im = self.img.convert("RGB").resize((256, 64), Image.NEAREST)
            elif k == "tiles" and self.name and self.name.endswith("_party"):
                g = G._grid(self.img, (16, 16))
                g = [row + [None] * 8 for row in g] + [[None] * 24] * 5
                data = G.sprite(g)
                own = data[63]
                opts = (None, 1, own, 12)
                im = Image.new("RGB", (24, 21))
                for y in range(21):
                    for p in range(12):
                        b = data[y * 3 + p // 4] >> (6 - 2 * (p % 4)) & 3
                        if opts[b] is not None:
                            im.putpixel((2 * p, y), G.PALETTE[opts[b]])
                            im.putpixel((2 * p + 1, y), G.PALETTE[opts[b]])
                im = im.crop((0, 0, 16, 16)).resize((128, 128), Image.NEAREST)
            elif k == "icons":
                im = G.icon_image(self.img).resize((216, 216), Image.NEAREST)
            elif k == "splash":
                g = G._grid(self.img, (320, 200))
                im = G.bm_image(G.bm_cells(g, 40, 25), 40, 25).resize((264, 165), Image.NEAREST)
            elif k == "walls" and os.path.exists(self.pr.p("art", "walls", self.name or "", "goldbox.json")):
                im = self.img.convert("RGB").resize((264, 264), Image.NEAREST)   # the game's own pieces
            else:
                size = ART_KINDS[k][0]
                g = G._grid(self.img, size)
                group = [g]
                if k == "walls":
                    other = "door" if self.part.get() == "wall" else "wall"
                    group.append(G._grid(self.pr.image("art/walls/%s/%s.png" % (self.name, other)), size))
                elif k in ("tiles", "icons"):
                    for n in self.pr.list_art(k)[:60]:
                        if n != self.name and not n.endswith("_party"):
                            group.append(G._grid(self.pr.image("art/%s/%s.png" % (k, n)), size))
                mc1, mc2, _c = G.pick_colours(group)
                shared = (0, mc1, mc2)
                cw, ch = size[0] // 8, size[1] // 8
                im = G.cells_image(G.grid_cells(g, shared, cw, ch), shared, cw, ch)
                im = im.resize((264, 264) if size[0] >= 88 else (size[0] * (264 // size[0]),) * 2, Image.NEAREST)
        except Exception as ex:
            self.app.say("preview: %s" % ex, RED)
            return
        self._ph2 = ImageTk.PhotoImage(im)
        self.c64.delete("all")
        self.c64.create_image(0, 0, image=self._ph2, anchor="nw")

    def set_colour(self, which, i):
        self.colours[which] = i
        self.cur_lbl.config(text="LEFT: %s   RIGHT: %s" % (G.NAMES[self.colours[0]].upper(), G.NAMES[self.colours[1]].upper()))

    def pos(self, ev):
        z = self.zoom()
        x, y = int(self.cv.canvasx(ev.x) // z), int(self.cv.canvasy(ev.y) // z)
        if self.mc():
            x &= ~1
        return x, y

    def plot(self, x, y, col, check=True):
        if check and not self.allowed(x, y, col):
            return
        if 0 <= x < self.img.width and 0 <= y < self.img.height:
            rgb = G.PALETTE[col] + (255,)
            self.img.putpixel((x, y), rgb)
            if self.mc() and x + 1 < self.img.width:
                self.img.putpixel((x + 1, y), rgb)

    def push_undo(self):
        self.undo_stack.append(self.img.copy())
        del self.undo_stack[:-30]

    def undo(self):
        if self.undo_stack:
            self.img = self.undo_stack.pop()
            self.store()
            self.redraw()

    def press(self, ev, btn):
        if self.img is None:
            return
        x, y = self.pos(ev)
        col = self.colours[btn]
        t = self.toolv.get()
        if t == "pick":
            p = self.img.getpixel((min(x, self.img.width - 1), min(y, self.img.height - 1)))
            self.set_colour(btn, G.nearest(p[:3]))
            return
        self.push_undo()
        self._told = False
        self.start = (x, y)
        if t == "pen":
            self.plot(x, y, col)
            self.redraw()
        elif t == "fill":
            self.flood(x, y, col)
            self.store()
            self.redraw()

    def move(self, ev, btn):
        if self.img is None or self.toolv.get() != "pen":
            return
        x, y = self.pos(ev)
        self.plot(x, y, self.colours[btn])
        self.redraw()

    def release(self, ev, btn):
        if self.img is None:
            return
        t = self.toolv.get()
        x, y = self.pos(ev)
        col = self.colours[btn]
        if t in ("line", "box") and hasattr(self, "start"):
            x0, y0 = self.start
            if t == "line":
                n = max(abs(x - x0), abs(y - y0), 1)
                for i in range(n + 1):
                    self.plot(round(x0 + (x - x0) * i / n), round(y0 + (y - y0) * i / n), col)
            else:
                for xx in range(min(x0, x), max(x0, x) + 1):
                    self.plot(xx, y0, col)
                    self.plot(xx, y, col)
                for yy in range(min(y0, y), max(y0, y) + 1):
                    self.plot(x0, yy, col)
                    self.plot(x, yy, col)
            self.redraw()
        if t in ("pen", "line", "box"):
            self.store()

    def flood(self, x, y, col):
        if not (0 <= x < self.img.width and 0 <= y < self.img.height):
            return
        target = self.img.getpixel((x, y))
        rgb = G.PALETTE[col] + (255,)
        if target == rgb:
            return
        stack = [(x, y)]
        area = set()
        while stack:
            a, b = stack.pop()
            if (a, b) in area or not (0 <= a < self.img.width and 0 <= b < self.img.height):
                continue
            if self.img.getpixel((a, b)) == target:
                area.add((a, b))
                stack += [(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)]
        by_cell = {}
        for a, b in area:
            by_cell.setdefault((a // 8, b // 8), []).append((a, b))
        for pts in by_cell.values():                    # the rules decide cell by cell
            if self.allowed(pts[0][0], pts[0][1], col):
                for a, b in pts:
                    self.img.putpixel((a, b), rgb)

    def store(self):
        self.pr.set_image(self.rel(), self.img)
        self.app.update_title()
        if self.rule() == "char" and not (self.shared_key() and self.pr.doc.get("shared_colours", {}).get(self.shared_key())):
            self.work_out_shared()

    # ---------------------------------------------------------------- files
    def new(self):
        k = self.kind.get()
        if k in ("font", "combatfont"):
            return
        if k == "tiles":
            used = set(self.pr.tiles())
            free = [i for i in range(45) if i not in used]
            if not free:
                self.app.say("all 45 tiles are used", RED)
                return
            name = simple_ask(self, "Name of the new tile", "tile")
            if not name:
                return
            name = "%02d_%s" % (free[0], re.sub(r"\W+", "_", name).lower())
        else:
            name = simple_ask(self, "Name of the new %s" % k[:-1], "new")
            if not name:
                return
            name = re.sub(r"\W+", "_", name).lower()
        if name in self.pr.list_art(k):
            self.app.say("there is already one called %s" % name, RED)
            return
        w, h = ART_KINDS[k][0]
        if k == "walls":
            first = self.pr.list_art("walls")
            for part in ("wall", "door"):
                src = self.pr.image("art/walls/%s/%s.png" % (first[0], part)).copy() if first else Image.new("RGBA", (w, h), (0, 0, 0, 255))
                self.pr.set_image("art/walls/%s/%s.png" % (name, part), src)
            os.makedirs(self.pr.p("art", "walls", name), exist_ok=True)
        else:
            blank = (0, 0, 0, 0) if k == "icons" else (0, 0, 0, 255)
            self.pr.set_image("art/%s/%s.png" % (k, name), Image.new("RGBA", (w, h), blank))
        self.app.changed()
        self.fill()
        names = self.pr.list_art(k)
        if name in names:
            self.lb.selection_clear(0, "end")
            self.lb.selection_set(names.index(name))
            self.pick()

    def rename(self):
        k = self.kind.get()
        if k in ("font", "combatfont") or not self.name:
            return
        new = simple_ask(self, "New name", self.name)
        if not new or new == self.name:
            return
        new = re.sub(r"\W+", "_", new).lower()
        if k == "tiles":
            m = re.match(r"(\d+)_", self.name)
            new = "%s_%s" % (m.group(1), re.sub(r"^\d+_", "", new)) if m else new
        self.pr.save()
        old_p = self.pr.p("art", k, self.name + ("" if k == "walls" else ".png"))
        new_p = self.pr.p("art", k, new + ("" if k == "walls" else ".png"))
        os.rename(old_p, new_p)
        self.pr.images.clear()
        # things that use the name
        if k == "icons":
            for mo in self.pr.monsters:
                if mo.get("icon") == self.name:
                    mo["icon"] = new
            for c in self.pr.doc.get("party", []):
                if c.get("icon") == self.name:
                    c["icon"] = new
        if k == "walls":
            for m in self.pr.maps.values():
                if m.get("wallset") == self.name:
                    m["wallset"] = new
        if k == "pictures":
            for m in self.pr.maps.values():
                for e in m["events"]:
                    e["script"] = re.sub(r"(picture\s+)%s\b" % re.escape(self.name), r"\g<1>%s" % new, e["script"])
        self.pr.save()
        self.app.update_title()
        self.fill()

    def delete(self):
        k = self.kind.get()
        if k in ("font", "combatfont") or not self.name:
            return
        if not messagebox.askyesno(APP, "Delete %s?" % self.name):
            return
        self.pr.save()
        import shutil
        p = self.pr.p("art", k, self.name)
        if k == "walls":
            shutil.rmtree(p, ignore_errors=True)
        elif os.path.exists(p + ".png"):
            os.remove(p + ".png")
        self.pr.images.clear()
        self.fill()

    def import_png(self):
        """Any picture -> C64 art in the Gold Box manner: multicolour pixels, the colour rules of
        this kind of art, dithered shading (the converter in c64gfx)."""
        if self.img is None:
            return
        p = filedialog.askopenfilename(filetypes=[("Pictures", "*.png *.gif *.jpg *.jpeg *.bmp"), ("All files", "*.*")])
        if not p:
            return
        k = self.kind.get()
        self.push_undo()
        src = Image.open(p)
        try:
            if k in ("font", "combatfont"):
                im = src.convert("RGBA").resize(self.size(), Image.NEAREST)
            elif k in ("icons", "splash"):
                im, _ = G.convert(src, self.size(), "bitmap", dither=0.3 if k == "splash" else 0.75)
            else:
                im, _ = G.convert(src, self.size(), "char", dither=0.75 if k in ("pictures", "backdrops", "walls") else 0.3)
        except Exception as ex:
            self.app.say("can't convert %s: %s" % (os.path.basename(p), ex), RED)
            return
        self.img = im
        self.store()
        self.redraw()
        self.app.say("converted to C64 colours (dithered); undo puts the old picture back", GREEN)

    def import_cart(self):
        """Pictures, combat icons and wall sets (and optionally the font) from a Gold Box cartridge."""
        p = filedialog.askopenfilename(filetypes=[("Gold Box cartridge", "*.crt *.zip"), ("All files", "*.*")])
        if not p:
            return
        from advstudio import cartart
        font = messagebox.askyesno(APP, "Also use the game's font for the adventure's text?")
        self.pr.save()
        try:
            done = cartart.import_cart(p, self.pr, font=font, log=lambda m: self.app.say(m, GREEN))
        except Exception as ex:
            self.app.say("can't read %s: %s" % (os.path.basename(p), ex), RED)
            return
        self.pr.save()                  # (the imported art goes to the art folders now)
        self.app.changed()
        self.fill()
        self.app.say("%d pictures, %d icons, %d wall sets added" % (len(done["pictures"]), len(done["icons"]),
                                                                   len(done["walls"])), GREEN)

    def export_png(self):
        if self.img is None:
            return
        p = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")])
        if p:
            self.img.save(p)
            self.app.say("written " + p, GREEN)

    def set_blocked(self):
        m = re.match(r"(\d+)_", self.name or "")
        if not m:
            return
        idx = int(m.group(1))
        b = set(self.pr.doc.get("blocked_tiles", []))
        b.add(idx) if self.blocked.get() else b.discard(idx)
        self.pr.doc["blocked_tiles"] = sorted(b)
        self.app.changed()


# ============================================================================= compile & play
class BuildScreen(Screen):
    title = "Compile the game"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        r = tk.Frame(self, bg=BG)
        r.pack(fill="x", pady=4)
        button(r, "Compile for CMD HD", self.compile, fg=GREEN).pack(side="left", padx=4)
        button(r, "Compile EasyFlash cartridge", self.compile_crt, fg=GREEN).pack(side="left", padx=4)
        button(r, "Test play", lambda: self.play(), fg=HI).pack(side="left", padx=4)
        button(r, "Test play cartridge", lambda: self.play_crt(), fg=HI).pack(side="left", padx=4)
        self.with_reu = tk.BooleanVar(value=False)
        tk.Checkbutton(r, text="test play with an REU", variable=self.with_reu, bg=BG, fg=FG, selectcolor=BG,
                       activebackground=BG, font=FONT_S).pack(side="left", padx=8)
        label(r, "tape side (min, 0 = one tape)", font=FONT_S).pack(side="left", padx=(8, 2))
        self.tape_min = tk.StringVar(value=str(self.pr.doc.get("tape_minutes", 0) or 0))
        entry(r, self.tape_min, 4).pack(side="left")
        label(r, "from", font=FONT_S).pack(side="left")
        self.play_from = tk.StringVar(value=self.PLAY_FROM[0])
        combo(r, self.PLAY_FROM, self.play_from, 14).pack(side="left", padx=4)
        self.log = tk.Text(self, bg="#000020", fg=FG, font=FONT_S, height=30)
        self.log.pack(fill="both", expand=True, pady=4)
        self.result = None
        self.say(HELP_CMD)

    def say(self, s):
        self.log.insert("end", s + "\n")
        self.log.see("end")

    def compile(self, crt=False):
        from advstudio.build import Builder, BuildError
        from advstudio.easyflash import TooBig
        try:                                        # (the tape's side length: the adventure's)
            m = max(0.0, float(self.tape_min.get() or 0))
            if m != float(self.pr.doc.get("tape_minutes", 0) or 0):
                self.pr.doc["tape_minutes"] = m
                self.pr.dirty = True
        except (ValueError, AttributeError):
            pass
        self.app.save()
        self.log.delete("1.0", "end")
        from advstudio import version as V
        self.say("compiling %s ... (studio %s)" % (self.pr.doc.get("title"), V.text()))
        try:
            b = Builder(self.pr, log=self.say)
            b.build()
            res = b.write(self.pr.p("build"))
            self.builder = b
            if crt:
                try:
                    res["crt"] = b.write_crt(self.pr.p("build"))
                except TooBig as ex:
                    self.say("")
                    self.say("THE ADVENTURE IS TOO BIG FOR AN EASYFLASH CARTRIDGE: %s." % ex)
                    self.say("Make it smaller (fewer or smaller pictures, wall sets, maps), or play it")
                    self.say("from the CMD HD / disk build, which has no such limit.")
                    res["crt"] = None
                except Exception as ex:             # (the other releases are made already)
                    res["crt"] = None
                    res["failed"]["EasyFlash cartridge"] = "%s: %s" % (type(ex).__name__, ex)
        except BuildError as ex:
            self.say("\nTHE GAME COULD NOT BE COMPILED. FIX THESE FIRST:")
            for p in ex.problems:
                self.say("  - " + p)
            return None
        except Exception as ex:
            self.say("ERROR: %s" % ex)
            return None
        self.result = res
        self.say("")
        self.say("DONE. %d files, %d bytes." % (res["files"], res["bytes"]))

        def many(lst):
            return ("NOT MADE" if not lst else lst[0] if len(lst) == 1 else
                    "%d disks, %s ... %s" % (len(lst), lst[0], os.path.basename(lst[-1])))
        self.say("  CMD HD package (ARC 2.50):  %s" % (res["arc"] or "NOT MADE"))
        if res["arc"]:
            self.say("      unpacks into the directory  %s" % res["folder"])
        self.say("  1581 disk (.d81, VICE):     %s" % many(res.get("d81s")))
        self.say("  1571 disks (.d71):          %s" % many(res.get("d71")))
        self.say("  1541 disks (.d64):          %s" % many(res.get("d64")))
        self.say("  datasette (.tap):           %s" % many(res.get("tap")))
        self.say("  the files (zip / folder):   %s" % (res["zip"] or "NOT MADE"))
        if res.get("crt"):
            self.say("  EasyFlash cartridge:        %s" % res["crt"]["crt"])
        for what, why in res.get("failed", {}).items():
            self.say("  NOT MADE - %s: %s" % (what, why))
        self.say("  " + res["easyflash"])
        self.say("")
        self.say(HELP_CMD)
        return res

    PLAY_FROM = ["the drive", "1541 disks", "1571 disks", "1581 disks"]   # (the tape: play the .tap in VICE)   # (a 1581 on one disk: the drive)

    def compile_crt(self):
        return self.compile(crt=True)

    def play(self, start=None):
        res = self.compile()
        if res:
            kind = {"1541 disks": "1541", "1571 disks": "1571", "1581 disks": "1581"}.get(self.play_from.get())
            sets = res.get("disks%s" % kind) if kind else None
            if kind and not sets and not (kind == "1581" and res.get("d81s")):
                self.say("NO %s DISKS TO PLAY FROM: see above." % kind)
                return
            PlayWindow(self.app, res["disk"], builder=self.builder, start=start, reu=self.with_reu.get(),
                       disks1541=sets or None, drive=kind or "1541")

    def play_crt(self):
        res = self.compile(crt=True)
        if res and res.get("crt"):
            PlayWindow(self.app, self.pr.p("build", "drive"), cart=res["crt"], builder=self.builder)

    @staticmethod
    def quick_play(app):
        app.show(BuildScreen)
        app.screen.play()


HELP_CMD = """HOW TO PLAY IT
  CMD HD:   copy the .ARC file to the HD (any native partition) and unpack it with ARC 2.50:
            ARC/X NAME   - it makes the game's own directory.  Change into it (CD:NAME), then
            LOAD"GAME",<device>  and  RUN.  The game loads everything else from the same place.
            (Or copy the files from the zip into a directory yourself.)
  EASYFLASH: write the .crt to the cartridge (EasyProg) and switch on.  It asks which drive
            saved games go to (8 unless you pick another).  The compile log says how much of
            the 1 MB the game takes.
  1581:     write the .d81 to a disk;  LOAD"GAME",8  RUN.  An adventure too big for one 1581
            disk (with room left for saved games) comes as NAME_1.d81, NAME_2.d81 ...: start
            those with LOAD"*",8  RUN (BOOT), and the game asks for the disk it needs.
  1541:     write the .d64 images to disks (NAME_1.d64 is disk 1);  LOAD"*",8  RUN  (BOOT, the
            first file of disk 1).  A bigger adventure is spread over several disks: the game
            asks for the one it needs ("INSERT DISK 2, THEN PRESS A KEY") and saves on disk 1.
  TAPE:     the .tap is the game tape: LOAD, RUN.  It asks whether to make a new save tape
            (a blank tape of your own: every file the game writes, at full size, with markers) -
            the first time, yes.  With an REU the whole game tape goes into it at once; without
            one, expect to wind the tape.  Not with a JiffyDOS KERNAL (it has no tape routines).
  1571:     the same with the .d71 images (both sides of each disk: BOOT puts the drive in 1571
            mode - a 1571 starts as a 1541 on a C64).
  WITH AN REU (disk, CMD HD, SD2IEC, VICE - not the cartridge): LOAD"REU",<device> and RUN
            instead.  The same game, keeping its files in the REU (1700, 1764, 1750 or bigger:
            it measures the REU and fills it; files that don't fit come from the drive): it asks
            whether to load them all now (A) or each one the first time it's needed (RETURN).
            Without an REU it simply starts the game from the drive.
  VICE:     attach the .d81 to drive 8 (1581) or a CMD HD image, then LOAD"GAME",8  RUN.
  SD2IEC:   copy the files to a folder;  LOAD"GAME",8  RUN.
Saved games are written to the same drive (files S + the adventure's id: one save disk can
serve many adventures)."""


class PlayWindow(tk.Toplevel):
    """Test play: the compiled game in the built-in C64 emulator, with a tester's panel - where the
    party is (and jump it anywhere), the party (heal, feed, money), flags, counters and quest
    stages by name (double-click to change), the events on this square, and snapshots."""
    KEYS = {"Up": 145, "Down": 17, "Left": 157, "Right": 29, "Return": 13, "space": 32, "BackSpace": 20}

    def __init__(self, app, disk, cart=None, builder=None, start=None, reu=False, disks1541=None, drive="1541"):
        super().__init__(app)
        from advstudio.playtest import Tester
        self.app = app
        self.reu = reu and not cart
        from advstudio import version as V
        self.disks1541 = disks1541 if not cart else None
        self.title("%s%s - %s" % ("Test play (EasyFlash cartridge)" if cart else
                                  "Test play (with an REU)" if self.reu else "Test play",
                                  " from %d %s disks" % (len(self.disks1541), drive) if self.disks1541 else "",
                                  V.text()))
        self.drive_kind = drive
        self.configure(bg=BG)
        os.makedirs(disk, exist_ok=True)
        if builder is None:
            from advstudio.build import Builder
            builder = Builder(app.project, log=lambda *a: None)
            builder.build()
        self.cart = cart
        self.t = Tester(disk, builder, cart, reu=self.reu, disks1541=self.disks1541, swap_by_itself=False)
        self.emu = self.t.emu
        self.snaps = []
        left = tk.Frame(self, bg="black")
        left.pack(side="left", fill="y")
        self.cv = tk.Canvas(left, width=704, height=464, bg="black", highlightthickness=0, takefocus=1)
        self.cv.pack()
        self.hint = label(left, "CLICK THE SCREEN, THEN KEYS GO TO THE C64: WASD / CURSOR KEYS, LETTERS, RETURN.",
                          fg=GREY, font=FONT_S)
        self.hint.pack(fill="x")
        self.status = label(left, "", fg=CYAN, font=FONT_S, justify="left")
        self.status.pack(fill="x", anchor="w")
        label(left, "STUDIO " + V.text(), fg=GREY, font=FONT_S).pack(anchor="e", padx=4)
        self.cv.bind("<Key>", self.key)
        self.cv.bind("<Button-1>", lambda e: self.cv.focus_set())
        self.cv.bind("<FocusIn>", lambda e: self.hint.config(fg=GREY, text="KEYS GO TO THE C64: WASD / CURSOR KEYS, "
                                                                           "LETTERS, RETURN."))
        self.cv.bind("<FocusOut>", lambda e: self.hint.config(fg=RED, text="CLICK THE SCREEN TO TYPE TO THE C64."))
        self.panel(tk.Frame(self, bg=BG))
        self.busy = False
        self.cv.focus_set()
        if start:
            self.t.start_new(start)
        self.settle()

    # ---------------------------------------------------------------- the panel
    def panel(self, p):
        p.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        if self.disks1541:                       # the 1541 drive: the tester changes the disk
            f = boxed(p, "Drive 8: the %s disks" % self.drive_kind)
            f.pack(fill="x", pady=(0, 4))
            for n in range(1, len(self.disks1541) + 1):
                button(f, "Disk %d" % n, lambda n=n: self.insert(n)).pack(side="left", padx=2, pady=2)
            self.drive_lbl = label(f, "", fg=CYAN, font=FONT_S)
            self.drive_lbl.pack(side="left", padx=8)
            self.insert(1)
        f = boxed(p, "Where")
        f.pack(fill="x")
        self.where = label(f, "", font=FONT_S, justify="left")
        self.where.grid(row=0, column=0, columnspan=6, sticky="w", padx=4)
        self.wmap, self.wx, self.wy, self.wf = (tk.StringVar(value=list(self.t.maps)[0] if self.t.maps else ""),
                                               tk.StringVar(), tk.StringVar(), tk.StringVar(value="N"))
        combo(f, list(self.t.maps), self.wmap, 14).grid(row=1, column=0, padx=2, sticky="w")
        label(f, "X", font=FONT_S).grid(row=1, column=1)
        entry(f, self.wx, 3).grid(row=1, column=2)
        label(f, "Y", font=FONT_S).grid(row=1, column=3)
        entry(f, self.wy, 3).grid(row=1, column=4)
        combo(f, list("NESW"), self.wf, 2).grid(row=1, column=5, padx=2)
        button(f, "Go there", self.go).grid(row=2, column=0, sticky="w", padx=2, pady=2)
        self.here = label(f, "", fg=GREY, font=FONT_S, justify="left", wraplength=420)
        self.here.grid(row=3, column=0, columnspan=6, sticky="w", padx=4)

        f = boxed(p, "Party")
        f.pack(fill="x", pady=4)
        self.plb = listbox(f, width=72, height=6)
        self.plb.pack(padx=4, pady=2)
        r = tk.Frame(f, bg=BG)
        r.pack(fill="x")
        button(r, "Heal all", lambda: self.cheat(self.t.heal)).pack(side="left", padx=2)
        button(r, "Cure all", lambda: self.cheat(self.t.cure)).pack(side="left", padx=2)
        button(r, "Feed all", lambda: self.cheat(self.t.feed)).pack(side="left", padx=2)
        button(r, "Each +£1", lambda: self.cheat(lambda: self.t.give(1))).pack(side="left", padx=2)
        button(r, "Each +1s", lambda: self.cheat(lambda: self.t.give(0, 1))).pack(side="left", padx=2)
        button(r, "Each +6d", lambda: self.cheat(lambda: self.t.give(0, 0, 6))).pack(side="left", padx=2)

        f = boxed(p, "Flags, counters, quests  (double-click to change)")
        f.pack(fill="both", expand=True)
        self.vlb = listbox(f, width=56, height=12)
        self.vlb.pack(padx=4, pady=2, fill="both", expand=True)
        self.vlb.bind("<Double-Button-1>", self.change_var)
        self.vrows = []

        r = boxed(p, "Snapshots")
        r.pack(fill="x", pady=4)
        rr = tk.Frame(r, bg=BG)
        rr.pack(fill="x")
        button(rr, "Snapshot", self.snap).pack(side="left", padx=2)
        button(rr, "Back to last", self.back).pack(side="left", padx=2)
        button(rr, "Restart", self.restart).pack(side="left", padx=2)
        button(rr, "Screenshot", self.shot).pack(side="left", padx=2)
        self.snapmsg = label(r, "", fg=GREY, font=FONT_S)
        self.snapmsg.pack(anchor="w", padx=4)

    # ---------------------------------------------------------------- running
    SYMS = {"space": " ", "period": ".", "comma": ",", "minus": "-", "plus": "+", "slash": "/", "colon": ":",
            "semicolon": ";", "apostrophe": "'", "quotedbl": '"', "exclam": "!", "question": "?",
            "asterisk": "*", "equal": "=", "numbersign": "#", "dollar": "$", "percent": "%",
            "ampersand": "&", "parenleft": "(", "parenright": ")", "less": "<", "greater": ">",
            "at": "@", "sterling": "\\", "KP_Enter": "\r"}

    def key(self, ev):
        """A key for the C64.  The key's name (keysym) is used first: with some keyboard input
        methods Tk gives letters after the first with no character."""
        sym = ev.keysym or ""
        k = self.KEYS.get(sym)
        if k is None:
            ch = sym if len(sym) == 1 else self.SYMS.get(sym) or (sym[3:] if sym.startswith("KP_") and len(sym) == 4
                                                               else "") or (ev.char or "")
            if len(ch) == 1 and 32 <= ord(ch) < 127:
                k = 13 if ch == "\r" else ord(ch.upper())
                if ch.isalpha() and getattr(ev, "state", 0) & 1:
                    k |= 0x80               # SHIFT + a letter: the C64's shifted letter (in a shop
                                            # SHIFT+S takes a shilling back)
        if k is None:
            return "break"
        self.emu.keys([k])                  # (queued even while the game is busy: none are lost)
        self.status.config(text="KEY %s" % (chr(k) if 32 < k < 127 else {13: "RETURN", 32: "SPACE"}.get(k, k)),
                           fg=GREY)
        if not self.busy:
            self.settle()
        return "break"

    def insert(self, n):
        """1541 disks: disk n into the drive (then press a key at the game's INSERT DISK)."""
        self.t.insert(n)
        self.drive_lbl.config(text="DISK %d IS IN THE DRIVE" % n)
        self.cv.focus_set()

    def settle(self):
        """Run until the game waits for a key (a little at a time, so the window stays alive)."""
        self.busy = True
        r = self.emu.run(3_000_000)
        while r == "key" and self.emu.keyq:
            r = self.emu.run(3_000_000)
        self.show()
        if r == "steps":
            self.after(1, self.settle)
            return
        self.busy = False
        if r == "halt":
            self.t.ended = True
            self.status.config(text="THE PROGRAM ENDED", fg=RED)
        self.refresh()

    def show(self):
        self._ph = ImageTk.PhotoImage(self.emu.image(2))
        self.cv.delete("all")
        self.cv.create_image(0, 0, image=self._ph, anchor="nw")

    def refresh(self):
        t = self.t
        w = t.where()
        self.where.config(text="%s  %d,%d FACING %s   DAY %d %02d:%02d%s" % (
            w["map"].upper(), w["x"], w["y"], w["facing"], w["day"], w["hour"], w["minute"],
            "" if w["on_map"] else "   (IN A MENU, FIGHT OR SCRIPT)"))
        evs = t.events_here()
        self.here.config(text=("ON THIS SQUARE: " + ", ".join("%s (%s%s)" % (e["name"], e.get("trigger", "step"),
                                                                            ", once" if e.get("once") else "")
                                                            for e in evs)) if evs else "")
        if not self.wx.get():
            self.wmap.set(w["map"])
            self.wx.set(str(w["x"]))
            self.wy.set(str(w["y"]))
        self.plb.delete(0, "end")
        for c in t.party():
            p, s_, d = c["coins"]
            self.plb.insert("end", "%-10s %-7s HP %2d/%-2d %-4s MEALS %-2d %s%s  £%d %ds %dd%s" % (
                c["name"], c["class"], c["hp"], c["hpmax"], c["status"], c["meals"],
                "HUNGRY %d" % c["hunger"] if c["hunger"] else "FED",
                "" if c["fed"] == 255 else " (ATE %dH AGO)" % c["fed"], p, s_, d,
                "  NOTES %d+%d" % c["notes"] if any(c["notes"]) else "") + ("  " + c["affl"] if c["affl"] else ""))
        self.vrows = []
        self.vlb.delete(0, "end")
        for q, (n, name) in t.quests().items():
            self.vrows.append(("quest", q))
            self.vlb.insert("end", "QUEST %s: %d %s" % (q, n, name))
        for k, v in t.counters().items():
            self.vrows.append(("counter", k))
            if k == "reputation":
                self.vlb.insert("end", "REPUTATION = %d %s" % (v, t.reputation()[1].upper()))
            else:
                self.vlb.insert("end", "COUNTER %s = %d" % (k, v))
        for k, v in t.flags().items():
            self.vrows.append(("flag", k))
            self.vlb.insert("end", "%s %s" % ("[X]" if v else "[ ]", t.flag_label(k)))
        self.status.config(text="", fg=CYAN)

    def need_map(self):
        if self.busy:
            return False
        if not self.t.on_map():
            self.status.config(text="FINISH THE MENU, FIGHT OR SCRIPT FIRST (THE PARTY MUST BE WAITING ON THE MAP)",
                               fg=RED)
            return False
        return True

    def cheat(self, fn):
        if not self.need_map():
            return
        fn()
        self.t.redraw()                 # (works the party's numbers out again and draws the screen)
        self.show()
        self.refresh()

    def go(self):
        if not self.need_map():
            return
        try:
            self.t.warp(self.wmap.get(), int(self.wx.get()), int(self.wy.get()), self.wf.get() or None)
        except (ValueError, KeyError) as ex:
            self.status.config(text=str(ex).upper(), fg=RED)
            return
        self.show()
        self.refresh()
        self.cv.focus_set()

    def change_var(self, _e=None):
        sel = self.vlb.curselection()
        if not sel or self.busy:
            return
        kind, name = self.vrows[sel[0]]
        t = self.t
        if kind == "flag":
            t.set_flag(name, not t.flags()[name])
        elif kind == "counter":
            v = simple_ask(self, "%s (0-255)" % name, str(t.counters()[name]))
            if v is None or not v.isdigit():
                return
            t.set_counter(name, min(255, int(v)))
        else:
            from advstudio.quests import quests
            q = [x for x in quests(t.pr.doc) if x["name"] == name][0]
            opts = ["0 not begun"] + ["%d %s" % (i + 1, s["name"]) for i, s in enumerate(q.get("stages", []))]
            v = simple_ask(self, "%s - stage number:  %s" % (name, ",  ".join(opts)), str(t.quests()[name][0]))
            if v is None or not v.isdigit():
                return
            try:
                t.set_quest(name, int(v))
            except KeyError as ex:
                self.status.config(text=str(ex).upper(), fg=RED)
                return
        self.refresh()
        self.vlb.selection_set(sel[0])

    def snap(self):
        if self.busy:
            return
        self.snaps.append((self.emu.snapshot(), self.t.where()))
        w = self.t.where()
        self.snapmsg.config(text="%d SNAPSHOT%s - LAST AT %s %d,%d" % (len(self.snaps), "" if len(self.snaps) == 1 else "S",
                                                                       w["map"].upper(), w["x"], w["y"]))

    def back(self):
        if self.busy or not self.snaps:
            return
        self.emu.restore(self.snaps[-1][0])
        self.t.ended = False
        self.show()
        self.refresh()
        self.cv.focus_set()

    def restart(self):
        if self.busy:
            return
        from advstudio.playtest import Tester
        self.t = Tester(self.emu.disk, self.t.b, self.cart, reu=self.reu)
        self.emu = self.t.emu
        self.settle()

    def shot(self):
        path = os.path.join(self.app.project.root, "screenshot_%d.png" % (len(os.listdir(self.app.project.root))))
        self.emu.image(2).save(path)
        self.status.config(text="SAVED " + path, fg=GREEN)


def main():
    app = App(sys.argv[1] if len(sys.argv) > 1 else None)
    app.mainloop()


if __name__ == "__main__":
    main()
