"""
Artifact builder: turns LLM markdown into well-formatted Word (.docx) and
PowerPoint (.pptx) files.

* parse_markdown()      markdown -> blocks (headings, paragraphs, bullets, numbered,
                        code, tables) with inline **bold** / *italic* / `code`
* build_docx()          styled Word document (title page, headings, lists, tables, code)
* parse_slides()        "## Slide title / - bullet / Notes: ..." -> slide specs
* markdown_to_slides()  any markdown document -> slide specs (fallback)
* build_pptx()          16:9 dark J.A.R.V.I.S. themed deck: title slide, agenda,
                        content slides (auto-split, auto-size), speaker notes, closing
* deck_prompt() / document_prompt()   prompts that produce parseable output
* project_context()     README text when the topic is about this project (J.A.R.V.I.S.)
"""

import os
import re
import datetime

# ---------------------------------------------------------------------------
#  Markdown parsing
# ---------------------------------------------------------------------------

_BULLET_RE = re.compile(r"^(\s*)([-*•+])\s+(.*)$")
_NUM_RE = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
_HEAD_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def strip_inline(text):
    """Removes markdown inline markup, keeping the words."""
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return text.strip()


def inline_runs(text):
    """Splits text into [(segment, bold, italic, code)] following **bold**, *italic*, `code`."""
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    tokens = re.split(r"(\*\*.+?\*\*|__.+?__|`[^`]+`|(?<![\w*])\*(?!\s).+?(?<!\s)\*(?![\w*]))", text)
    runs = []
    for tok in tokens:
        if not tok:
            continue
        if (tok.startswith("**") and tok.endswith("**")) or (tok.startswith("__") and tok.endswith("__")):
            runs.append((tok[2:-2], True, False, False))
        elif tok.startswith("`") and tok.endswith("`"):
            runs.append((tok[1:-1], False, False, True))
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            runs.append((tok[1:-1], False, True, False))
        else:
            runs.append((tok, False, False, False))
    return runs


def _split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def clean_llm_markdown(md):
    """Removes chatty preambles / code fences an LLM may wrap around the content."""
    md = (md or "").strip()
    fence = re.match(r"^```(?:markdown|md)?\s*\n([\s\S]*?)\n```\s*$", md)
    if fence:
        md = fence.group(1)
    lines = md.splitlines()
    # Drop a leading "Here is..." line before the first heading.
    while lines and not lines[0].lstrip().startswith("#") and re.match(r"^(here('| i)s|sure|certainly|below)", lines[0].strip(), re.I):
        lines.pop(0)
    return "\n".join(lines).strip()


def parse_markdown(md):
    """Returns a list of block dicts."""
    blocks = []
    lines = clean_llm_markdown(md).splitlines()
    i = 0
    para = []

    def flush_para():
        if para:
            blocks.append({"type": "p", "text": " ".join(s.strip() for s in para)})
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_para()
            lang = stripped[3:].strip()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            blocks.append({"type": "code", "lang": lang, "text": "\n".join(code)})
            i += 1
            continue
        if not stripped:
            flush_para()
            i += 1
            continue
        m = _HEAD_RE.match(stripped)
        if m:
            flush_para()
            blocks.append({"type": "h", "level": len(m.group(1)), "text": strip_inline(m.group(2))})
            i += 1
            continue
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            flush_para()
            blocks.append({"type": "hr"})
            i += 1
            continue
        if "|" in stripped and i + 1 < len(lines) and _TABLE_SEP_RE.match(lines[i + 1]):
            flush_para()
            rows = [_split_row(stripped)]
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(_split_row(lines[i]))
                i += 1
            blocks.append({"type": "table", "rows": rows})
            continue
        bm, nm = _BULLET_RE.match(line), _NUM_RE.match(line)
        if bm or nm:
            flush_para()
            kind = "ul" if bm else "ol"
            items = []
            while i < len(lines):
                bm, nm = _BULLET_RE.match(lines[i]), _NUM_RE.match(lines[i])
                mm = bm if kind == "ul" else nm
                other = nm if kind == "ul" else bm
                if mm:
                    indent = len(mm.group(1).replace("\t", "    "))
                    items.append({"text": mm.group(3).strip(), "level": min(indent // 2, 3)})
                    i += 1
                elif other and len(other.group(1)) > 0:  # nested list of the other kind
                    items.append({"text": other.group(3).strip(), "level": min(len(other.group(1)) // 2, 3) or 1})
                    i += 1
                elif lines[i].strip() and lines[i].startswith(("   ", "\t")) and items:
                    items[-1]["text"] += " " + lines[i].strip()  # wrapped continuation
                    i += 1
                else:
                    break
            blocks.append({"type": kind, "items": items})
            continue
        para.append(stripped)
        i += 1
    flush_para()
    return blocks


# ---------------------------------------------------------------------------
#  Word document
# ---------------------------------------------------------------------------

def _add_runs(paragraph, text, base_size=None):
    from docx.shared import Pt, RGBColor
    for seg, bold, italic, code in inline_runs(text):
        run = paragraph.add_run(seg)
        run.bold = bold or None
        run.italic = italic or None
        if code:
            run.font.name = "Menlo"
            run.font.color.rgb = RGBColor(0xB4, 0x23, 0x18)
        if base_size:
            run.font.size = Pt(base_size)


def build_docx(title, md, path, subtitle=None, author="J.A.R.V.I.S."):
    """Writes a formatted .docx from markdown. Returns the path."""
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(1)
    sec.top_margin = sec.bottom_margin = Inches(1)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for lvl, size, color in ((1, 18, (0x1F, 0x3A, 0x8A)), (2, 14, (0x0E, 0x74, 0x90)), (3, 12, (0x33, 0x41, 0x55))):
        st = doc.styles[f"Heading {lvl}"]
        st.font.name = "Calibri"
        st.font.size = Pt(size)
        st.font.color.rgb = RGBColor(*color)
        st.font.bold = True

    # Title page
    for _ in range(6):
        doc.add_paragraph()
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run(title)
    r.bold = True
    r.font.size = Pt(28)
    r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x8A)
    if subtitle:
        s = doc.add_paragraph()
        s.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sr = s.add_run(subtitle)
        sr.font.size = Pt(14)
        sr.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
    d = doc.add_paragraph()
    d.alignment = WD_ALIGN_PARAGRAPH.CENTER
    dr = d.add_run(f"{author}  ·  {datetime.date.today().strftime('%B %d, %Y')}")
    dr.font.size = Pt(11)
    dr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    doc.add_page_break()

    blocks = parse_markdown(md)
    # The document title is already on the cover: skip a leading H1 that repeats it.
    if blocks and blocks[0]["type"] == "h" and blocks[0]["level"] == 1:
        blocks = blocks[1:]

    for b in blocks:
        kind = b["type"]
        if kind == "h":
            doc.add_heading(b["text"], level=min(max(b["level"] - (1 if b["level"] > 1 else 0), 1), 3))
        elif kind == "p":
            _add_runs(doc.add_paragraph(), b["text"])
        elif kind == "ul":
            for it in b["items"]:
                style = "List Bullet" if it["level"] == 0 else f"List Bullet {min(it['level'] + 1, 3)}"
                try:
                    p = doc.add_paragraph(style=style)
                except KeyError:
                    p = doc.add_paragraph(style="List Bullet")
                _add_runs(p, it["text"])
        elif kind == "ol":
            # Numbers written explicitly so every list restarts at 1 (Word's List Number style continues).
            n = 0
            for it in b["items"]:
                p = doc.add_paragraph()
                indent = 0.3 + 0.3 * it["level"]
                p.paragraph_format.left_indent = Inches(indent + 0.25)
                p.paragraph_format.first_line_indent = Inches(-0.25)
                p.paragraph_format.space_after = Pt(3)
                if it["level"] == 0:
                    n += 1
                    p.add_run(f"{n}.\t")
                else:
                    p.add_run("–\t")
                p.paragraph_format.tab_stops.add_tab_stop(Inches(indent + 0.25))
                _add_runs(p, it["text"])
        elif kind == "code":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25)
            pPr = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), "F1F5F9")
            pPr.append(shd)
            run = p.add_run(b["text"])
            run.font.name = "Menlo"
            run.font.size = Pt(9.5)
        elif kind == "table":
            rows = b["rows"]
            ncols = max(len(r) for r in rows)
            table = doc.add_table(rows=len(rows), cols=ncols)
            table.style = "Light Grid Accent 1"
            for ri, row in enumerate(rows):
                for ci in range(ncols):
                    cell = table.cell(ri, ci)
                    cell.text = ""
                    _add_runs(cell.paragraphs[0], row[ci] if ci < len(row) else "")
                    if ri == 0:
                        for run in cell.paragraphs[0].runs:
                            run.bold = True
            doc.add_paragraph()
        elif kind == "hr":
            doc.add_paragraph()

    # Page numbers in the footer
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run()
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    doc.save(path)
    return path


# ---------------------------------------------------------------------------
#  Slides
# ---------------------------------------------------------------------------

MAX_BULLETS = 6


def parse_slides(md):
    """
    Parses the deck format:
        # Deck title
        ## Slide title
        - bullet
          - sub-bullet
        Notes: speaker notes
    Returns (deck_title, [ {title, bullets:[(text, level)], notes} ]).
    """
    deck_title = None
    slides = []
    cur = None
    for raw in clean_llm_markdown(md).splitlines():
        line = raw.rstrip()
        s = line.strip()
        if not s or s.startswith("```"):
            continue
        h = _HEAD_RE.match(s)
        slide_label = re.match(r"^(?:\*\*)?slide\s*\d+\s*[:.\-–]\s*(.+?)(?:\*\*)?$", s, re.I)
        if h and len(h.group(1)) == 1 and deck_title is None and not slides and cur is None:
            deck_title = strip_inline(h.group(2))
            continue
        if h or slide_label:
            title = strip_inline(slide_label.group(1) if slide_label else h.group(2))
            title = re.sub(r"^slide\s*\d+\s*[:.\-–]\s*", "", title, flags=re.I)
            cur = {"title": title, "bullets": [], "notes": ""}
            slides.append(cur)
            continue
        notes = re.match(r"^(?:\*\*)?(?:speaker\s+)?notes?(?:\*\*)?\s*[:\-]\s*(.*)$", s, re.I)
        if notes and cur is not None:
            cur["notes"] = (cur["notes"] + " " + notes.group(1)).strip()
            continue
        if cur is None:
            continue
        bm, nm = _BULLET_RE.match(line), _NUM_RE.match(line)
        m = bm or nm
        if m:
            level = 1 if len(m.group(1).replace("\t", "    ")) >= 2 else 0
            cur["bullets"].append((strip_inline(m.group(3)), level))
        elif cur["bullets"] and not cur["notes"]:
            cur["bullets"].append((strip_inline(s), 0))
        else:
            cur["notes"] = (cur["notes"] + " " + strip_inline(s)).strip()
    slides = [sl for sl in slides if sl["title"] and (sl["bullets"] or sl["notes"])]
    return deck_title, slides


def markdown_to_slides(md, max_bullets=MAX_BULLETS):
    """Turns an ordinary markdown document into slides (one per H2/H3 section)."""
    slides = []
    cur = None
    for b in parse_markdown(md):
        if b["type"] == "h" and b["level"] >= 2:
            cur = {"title": b["text"], "bullets": [], "notes": ""}
            slides.append(cur)
        elif cur is None:
            continue
        elif b["type"] == "p":
            sentences = re.split(r"(?<=[.!?])\s+", strip_inline(b["text"]))
            cur["notes"] = (cur["notes"] + " " + strip_inline(b["text"])).strip()
            for snt in sentences[:2]:
                if len(cur["bullets"]) < max_bullets and snt:
                    cur["bullets"].append((_shorten(snt, 140), 0))
        elif b["type"] in ("ul", "ol"):
            for it in b["items"]:
                cur["bullets"].append((_shorten(strip_inline(it["text"]), 140), min(it["level"], 1)))
        elif b["type"] == "table":
            for row in b["rows"][1:max_bullets + 1]:
                cur["bullets"].append((_shorten(" — ".join(strip_inline(c) for c in row if c), 140), 0))
    return [s for s in slides if s["bullets"]]


def _shorten(text, n):
    text = text.strip()
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _split_overflow(slides, max_bullets=MAX_BULLETS):
    out = []
    for sl in slides:
        bullets = sl["bullets"]
        if len(bullets) <= max_bullets:
            out.append(sl)
            continue
        chunks = [bullets[i:i + max_bullets] for i in range(0, len(bullets), max_bullets)]
        for n, ch in enumerate(chunks):
            out.append({"title": sl["title"] + (" (cont.)" if n else ""), "bullets": ch,
                        "notes": sl["notes"] if n == 0 else ""})
    return out


THEME = {
    "bg": (0x0B, 0x12, 0x20),
    "panel": (0x11, 0x1B, 0x2E),
    "accent": (0x22, 0xD3, 0xEE),
    "accent2": (0x63, 0x66, 0xF1),
    "title": (0xF8, 0xFA, 0xFC),
    "body": (0xCB, 0xD5, 0xE1),
    "muted": (0x64, 0x74, 0x8B),
}


def build_pptx(deck_title, slides, path, subtitle=None, theme=None):
    """Writes a 16:9 themed deck. slides: [{title, bullets:[(text, level)], notes}]."""
    from pptx import Presentation
    from pptx.util import Inches, Pt, Emu
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

    th = dict(THEME, **(theme or {}))
    th.setdefault("font_title", "Calibri")
    th.setdefault("font_body", "Calibri")
    t_size = int(th.get("size_title", 32))          # content-slide title size (pt)
    b_size = int(th.get("size_body", 30))           # max body text size (pt)
    rgb = lambda k: RGBColor(*th[k])  # noqa: E731

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    W, H = prs.slide_width, prs.slide_height
    blank = prs.slide_layouts[6]

    def background(slide):
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = rgb("bg")

    def rect(slide, x, y, w, h, color, shape=MSO_SHAPE.RECTANGLE):
        shp = slide.shapes.add_shape(shape, x, y, w, h)
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(color)
        shp.line.fill.background()
        return shp

    def textbox(slide, x, y, w, h, text, size, color, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        tb = slide.shapes.add_textbox(x, y, w, h)
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text = text
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = rgb(color)
        r.font.name = th.get("font_title") if size >= 24 else th.get("font_body")
        return tb

    def footer(slide, n):
        textbox(slide, Inches(0.6), H - Inches(0.5), Inches(8), Inches(0.35), deck_title, 10, "muted")
        textbox(slide, W - Inches(1.4), H - Inches(0.5), Inches(0.8), Inches(0.35), str(n), 10, "muted", align=PP_ALIGN.RIGHT)

    slides = _split_overflow(slides)

    # Title slide
    s = prs.slides.add_slide(blank)
    background(s)
    rect(s, 0, 0, Inches(0.35), H, "accent")
    rect(s, Inches(0.35), 0, Inches(0.08), H, "accent2")
    textbox(s, Inches(1.2), Inches(2.3), Inches(11), Inches(1.6), deck_title, int(th.get("size_cover", 44)), "title", bold=True, anchor=MSO_ANCHOR.BOTTOM)
    rect(s, Inches(1.2), Inches(4.05), Inches(2.2), Inches(0.06), "accent")
    textbox(s, Inches(1.2), Inches(4.3), Inches(11), Inches(0.8),
            subtitle or "Presented by J.A.R.V.I.S.", 20, "body")
    textbox(s, Inches(1.2), Inches(5.1), Inches(11), Inches(0.5),
            datetime.date.today().strftime("%B %d, %Y"), 14, "muted")

    # Agenda
    agenda_items = [sl["title"] for sl in slides if not sl["title"].endswith("(cont.)")]
    agenda_items = [t for t in agenda_items if not re.match(r"^(agenda|outline|contents|table of contents|thank you|questions)", t, re.I)]
    if len(agenda_items) >= 4:
        s = prs.slides.add_slide(blank)
        background(s)
        textbox(s, Inches(0.8), Inches(0.5), Inches(11.5), Inches(0.9), "Agenda", t_size + 2, "title", bold=True)
        rect(s, Inches(0.8), Inches(1.35), Inches(1.4), Inches(0.05), "accent")
        cols = 2 if len(agenda_items) > 7 else 1
        per_col = -(-len(agenda_items) // cols)
        for c in range(cols):
            tb = s.shapes.add_textbox(Inches(0.9 + c * 6.0), Inches(1.75), Inches(5.6 if cols == 2 else 11), Inches(5))
            tf = tb.text_frame
            tf.word_wrap = True
            for k, item in enumerate(agenda_items[c * per_col:(c + 1) * per_col]):
                p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
                num = p.add_run()
                num.text = f"{c * per_col + k + 1:02d}   "
                num.font.size, num.font.bold, num.font.color.rgb = Pt(24), True, rgb("accent")
                r = p.add_run()
                r.text = item
                r.font.size, r.font.color.rgb = Pt(24), rgb("body")
                p.space_after = Pt(14)
        footer(s, len(prs.slides))

    # Content slides
    for sl in slides:
        s = prs.slides.add_slide(blank)
        background(s)
        rect(s, 0, 0, W, Inches(0.08), "accent")
        textbox(s, Inches(0.8), Inches(0.45), Inches(11.7), Inches(1.0), sl["title"], t_size, "title", bold=True,
                anchor=MSO_ANCHOR.MIDDLE)
        rect(s, Inches(0.8), Inches(1.45), Inches(1.4), Inches(0.05), "accent")

        bullets = sl["bullets"] or [(sl["notes"][:200], 0)]
        total_chars = sum(len(t) for t, _ in bullets)
        size = 30 if total_chars < 220 and len(bullets) <= 4 else 26 if total_chars < 380 else 22 if total_chars < 600 else 18
        size = max(12, min(size, b_size))
        panel = rect(s, Inches(0.8), Inches(1.8), Inches(11.75), Inches(4.95), "panel", MSO_SHAPE.ROUNDED_RECTANGLE)
        panel.adjustments[0] = 0.04
        tb = s.shapes.add_textbox(Inches(1.2), Inches(2.15), Inches(11.0), Inches(4.4))
        tf = tb.text_frame
        tf.word_wrap = True
        gap = 22 if len(bullets) <= 4 else 14
        for k, (text, level) in enumerate(bullets):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            p.level = 0
            p.space_after = Pt(gap if level == 0 else 8)
            marker = p.add_run()
            marker.text = ("▸  " if level == 0 else "      –  ")
            marker.font.size = Pt(size if level == 0 else size - 3)
            marker.font.color.rgb = rgb("accent" if level == 0 else "muted")
            marker.font.name = th.get("font_body")
            for seg, bold, italic, code in inline_runs(text):
                r = p.add_run()
                r.text = seg
                r.font.size = Pt(size if level == 0 else size - 3)
                r.font.bold = bold
                r.font.italic = italic
                r.font.color.rgb = rgb("title" if bold else "body")
                r.font.name = "Menlo" if code else th.get("font_body")
        if sl.get("notes"):
            s.notes_slide.notes_text_frame.text = sl["notes"]
        footer(s, len(prs.slides))

    # Closing slide
    s = prs.slides.add_slide(blank)
    background(s)
    rect(s, 0, H - Inches(0.35), W, Inches(0.35), "accent")
    textbox(s, 0, Inches(2.6), W, Inches(1.3), "Thank You", 54, "title", bold=True, align=PP_ALIGN.CENTER)
    textbox(s, 0, Inches(3.9), W, Inches(0.8), "Questions & Discussion", 22, "accent", align=PP_ALIGN.CENTER)

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    prs.save(path)
    return path


# ---------------------------------------------------------------------------
#  Prompts, context and offline fallback
# ---------------------------------------------------------------------------

_PROJECT_WORDS = re.compile(r"\b(jarvis|j\.a\.r\.v\.i\.s|this project|my project|our project|major project|minor project|the assistant)\b", re.I)


def project_context(topic, max_chars=7000):
    """If the topic is about this project, returns README + results as source material."""
    if not _PROJECT_WORDS.search(topic or ""):
        return ""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parts = []
    readme = next((os.path.join(root, n) for n in ("Readme.md", "README.md") if os.path.exists(os.path.join(root, n))), None)
    for p in [readme, os.path.join(root, "docs", "router_results.md")]:
        if p and os.path.exists(p):
            try:
                with open(p, encoding="utf-8", errors="ignore") as f:
                    parts.append(f"--- {os.path.basename(p)} ---\n" + f.read())
            except Exception:
                pass
    text = "\n\n".join(parts)
    return text[:max_chars]


def deck_prompt(topic, context="", n_slides=10):
    ctx = f"\nUse this source material as the factual basis (do not invent features or numbers):\n{context}\n" if context else ""
    return f"""Create a {n_slides}-slide presentation on: "{topic}".
{ctx}
Output ONLY markdown in exactly this format, nothing before or after:

# <Deck title>
## <Slide 1 title>
- <bullet, at most 15 words>
- <bullet>
  - <optional sub-bullet>
Notes: <2-3 sentences the presenter can say>
## <Slide 2 title>
...

Rules:
- {n_slides} slides, each with 3-5 concise bullets (no paragraphs) and a Notes line.
- Logical flow: introduction/problem, core content, examples or results, conclusion.
- Use **bold** for key terms sparingly. No slide numbers in titles. No title or thank-you slide (added automatically)."""


def document_prompt(topic, context="", kind="report"):
    ctx = f"\nUse this source material as the factual basis (do not invent features or numbers):\n{context}\n" if context else ""
    return f"""Write a well-structured, detailed {kind} on: "{topic}".
{ctx}
Output ONLY markdown (no preamble):
- Start with "# <Title>".
- Use "## " for main sections and "### " for subsections.
- Sections: Abstract/Overview, Introduction, Background, Core Concepts (several subsections),
  Applications or Implementation, Advantages and Limitations, Future Scope, Conclusion, References.
- Mix paragraphs with bullet lists; include at least one markdown table where it helps.
- Formal, clear language. 1500-2500 words. References as a numbered list."""


def fallback_outline(topic, kind="document"):
    """Used only when no LLM (Claude or Ollama) is reachable."""
    t = topic.strip().rstrip(".").title()
    return f"""# {t}

## Overview
- {t} is the subject of this {kind}.
- This outline was generated offline because no language model was reachable.
- Connect to the internet (Claude) or start Ollama for full content.

## Introduction
- Background and motivation for {t}
- Key questions this {kind} addresses

## Core Concepts
- Fundamental principles of {t}
- Important terminology
- How the main components fit together

## Applications
- Where {t} is used today
- Representative examples

## Challenges and Future Scope
- Current limitations
- Open problems and emerging directions

## Conclusion
- Summary of the main points on {t}
"""
