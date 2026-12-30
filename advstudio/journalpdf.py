"""
The printed journal as a PDF in which every entry is hidden until it is clicked - for the
purists, who should read only the entry the game sends them to.

Each entry's text sits in a PDF optional content group (a "layer") that is off when the file
opens, under a grey cover in a second group that is on; a link over the entry toggles the two
(a SetOCGState action: no JavaScript).  Clicking again hides it again.  The entry numbers are
always shown.  Written with the PDF core font Times (nothing to install, nothing embedded).

Viewers: desktop readers that do layers (Adobe Acrobat Reader, Foxit, PDF-XChange) follow the
clicks; web browsers' built-in viewers may not toggle them.  A viewer that ignores layers shows
every entry - the journal is never lost, only less secret.  Hidden entries print hidden: the HTML
and text journals print everything.
"""
from .pdffonts import WIDTHS

PAGE_W, PAGE_H = 595.0, 842.0          # A4 (LETTER: 612 x 792)
MARGIN = 56.0
BODY, LEAD = 11.0, 14.0                # the text's size and line spacing
HEAD, HEADGAP = 12.0, 6.0              # an entry's number
GAP = 14.0                             # between entries

_MAP = {"\u2018": "'", "\u2019": "\u2019", "\u201c": "\u201c", "\u201d": "\u201d", "\u2014": "\u2014",
        "\u2013": "\u2013", "\u2026": "\u2026", "\t": " "}


def _enc(s):
    """str -> cp1252 bytes (what cp1252 can't hold becomes '?')."""
    out = bytearray()
    for ch in s:
        ch = _MAP.get(ch, ch)
        try:
            out += ch.encode("cp1252")
        except UnicodeEncodeError:
            out += b"?"
    return bytes(out)


def _width(b, font, size):
    w = WIDTHS[font]
    return sum(w[c - 32] if c >= 32 else 0 for c in b) * size / 1000.0


def _lit(b):
    return b"(" + b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def _wrap(text, font, size, width):
    """A paragraph -> lines (cp1252 bytes) that fit the width."""
    lines, cur = [], b""
    for word in _enc(text).split():
        trial = cur + b" " + word if cur else word
        if _width(trial, font, size) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def make_pdf(title, entries, page=(PAGE_W, PAGE_H)):
    """entries: [(number, text)] in the order to print -> the PDF's bytes."""
    pw, ph = page
    width = pw - 2 * MARGIN
    # ---- the layout: pages of (entry index, heading y, [(line, y)], cover box) pieces
    pages = [[]]
    y = ph - MARGIN - 70                         # (the first page: the title above)
    blocks = []
    for n, text in entries:
        lines = []
        for para in [p for p in text.replace("\r", "").split("\n\n") if p.strip()]:
            if lines:
                lines.append(None)               # (a half line between paragraphs)
            lines += _wrap(" ".join(para.split()), "Times-Roman", BODY, width)
        blocks.append((n, lines or [b""]))
    for k, (n, lines) in enumerate(blocks):
        need = HEAD + HEADGAP + LEAD * 2
        if y - need < MARGIN:
            pages.append([])
            y = ph - MARGIN
        head_y = y - HEAD
        y = head_y - HEADGAP
        piece = {"k": k, "head": head_y, "lines": [], "top": y + 2}
        for ln in lines:
            step = LEAD / 2 if ln is None else LEAD
            if y - step < MARGIN:                # on over the page: the cover goes on too
                piece["bottom"] = y
                pages[-1].append(piece)
                pages.append([])
                y = ph - MARGIN
                piece = {"k": k, "head": None, "lines": [], "top": y + 2}
            y -= step
            if ln is not None:
                piece["lines"].append((ln, y + 3))
        piece["bottom"] = y - 2
        pages[-1].append(piece)
        y -= GAP

    # ---- the objects: 1 catalog, 2 pages, 3-5 fonts, then 2 groups an entry, then the pages
    objs = {}
    fonts = {3: "Times-Roman", 4: "Times-Bold", 5: "Times-Italic"}
    for i, f in fonts.items():
        objs[i] = b"<< /Type /Font /Subtype /Type1 /BaseFont /" + f.encode() + b" /Encoding /WinAnsiEncoding >>"
    nxt = 6
    oc_text, oc_cover = [], []
    for n, _l in blocks:
        objs[nxt] = b"<< /Type /OCG /Name " + _lit(_enc("Entry %d" % n)) + b" >>"
        objs[nxt + 1] = b"<< /Type /OCG /Name " + _lit(_enc("Entry %d (hidden)" % n)) + b" >>"
        oc_text.append(nxt)
        oc_cover.append(nxt + 1)
        nxt += 2
    kids = []
    for pno, pieces in enumerate(pages):
        c = []
        props, annots = [], []
        if pno == 0:
            t = _enc(title)
            c.append(b"BT /F2 20 Tf %.2f %.2f Td %s Tj ET" % ((pw - _width(t, "Times-Bold", 20)) / 2,
                                                             ph - MARGIN - 20, _lit(t)))
            for i, s in enumerate(("The Journal. Read an entry only when the game tells you to.",
                                   "Each entry is hidden: click it to read it, click again to hide it.")):
                b = _enc(s)
                c.append(b"BT /F3 11 Tf %.2f %.2f Td %s Tj ET" % ((pw - _width(b, "Times-Italic", 11)) / 2,
                                                                 ph - MARGIN - 42 - 14 * i, _lit(b)))
        for pc in pieces:
            k = pc["k"]
            n = blocks[k][0]
            if pc["head"] is not None:
                c.append(b"BT /F2 %.1f Tf %.2f %.2f Td %s Tj ET" % (HEAD, MARGIN, pc["head"],
                                                                   _lit(_enc("Entry %d" % n))))
            tname, cname = b"/T%d" % k, b"/C%d" % k
            props.append(tname + b" %d 0 R " % oc_text[k] + cname + b" %d 0 R" % oc_cover[k])
            c.append(b"/OC " + tname + b" BDC BT /F1 %.1f Tf" % BODY)
            for ln, ly in pc["lines"]:
                c.append(b"1 0 0 1 %.2f %.2f Tm %s Tj" % (MARGIN, ly, _lit(ln)))
            c.append(b"ET EMC")
            x0, y0, x1, y1 = MARGIN - 3, pc["bottom"], pw - MARGIN + 3, pc["top"]
            label = _enc("Entry %d - click to read" % n)
            c.append(b"/OC " + cname + b" BDC q 0.86 g %.2f %.2f %.2f %.2f re f "
                     b"BT /F3 10 Tf 0.35 g %.2f %.2f Td %s Tj ET Q EMC"
                     % (x0, y0, x1 - x0, y1 - y0, x0 + 8, (y0 + y1) / 2 - 3.5, _lit(label)))
            annots.append(b"<< /Type /Annot /Subtype /Link /Rect [%.2f %.2f %.2f %.2f] /Border [0 0 0] "
                          b"/A << /S /SetOCGState /State [/Toggle %d 0 R %d 0 R] >> >>"
                          % (x0, y0, x1, y1, oc_text[k], oc_cover[k]))
        stream = b"\n".join(c)
        cont = nxt
        objs[cont] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
        ann_refs = []
        for a in annots:
            objs[cont + 1 + len(ann_refs)] = a
            ann_refs.append(cont + 1 + len(ann_refs))
        pg = cont + 1 + len(ann_refs)
        objs[pg] = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.0f %.0f] /Contents %d 0 R "
                    b"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> /Properties << %s >> >> "
                    b"/Annots [%s] >>" % (pw, ph, cont, b" ".join(props),
                                          b" ".join(b"%d 0 R" % a for a in ann_refs)))
        kids.append(pg)
        nxt = pg + 1
    objs[2] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    allg = b" ".join(b"%d 0 R" % g for pair in zip(oc_text, oc_cover) for g in pair)
    objs[1] = (b"<< /Type /Catalog /Pages 2 0 R /PageMode /UseNone /OCProperties << /OCGs [%s] "
               b"/D << /Name (Journal) /ON [%s] /OFF [%s] /Order [] >> >> >>"
               % (allg, b" ".join(b"%d 0 R" % g for g in oc_cover), b" ".join(b"%d 0 R" % g for g in oc_text)))
    # ---- the file
    out = bytearray(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")
    offs = {}
    for i in sorted(objs):
        offs[i] = len(out)
        out += b"%d 0 obj\n" % i + objs[i] + b"\nendobj\n"
    xref = len(out)
    top = max(objs) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % top
    for i in range(1, top):
        out += b"%010d 00000 n \n" % offs[i] if i in offs else b"0000000000 65535 f \n"
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info << /Title %s /Producer (C64 Adventure Studio) >> >>\n" \
           % (top, _lit(_enc(title + " - Journal")))
    out += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)
