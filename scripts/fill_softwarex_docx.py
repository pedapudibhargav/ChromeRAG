#!/usr/bin/env python3
"""Fill SoftareX OSP Word template from SOFTWAREX_EXPANDED.md.

Applies SoftareX Guide-for-Authors hard rules:
- Official template styles (Heading1/Heading2/Body); no style definition edits
- Five main sections + declarations + references
- Figures embedded later via embed_softwarex_figures.py (≤6)
- Content from expanded SoftareX manuscript (~2.9k words)
"""

from __future__ import annotations

import os
import re
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14_NS = "http://schemas.microsoft.com/office/word/2010/wordml"
W = f"{{{W_NS}}}"
W14 = f"{{{W14_NS}}}"

# Official template: https://legacyfileshare.elsevier.com/promis_misc/softwarex-osp-template.docx
TEMPLATE = Path(
    os.environ.get(
        "SOFTWAREX_TEMPLATE", str(Path.home() / "Downloads" / "softwarex-osp-template.docx")
    )
)
EXPANDED = ROOT / "papers" / "softwarex" / "SOFTWAREX_EXPANDED.md"
OUT = ROOT / "papers" / "softwarex" / "ChromeRAG_SoftwareX_OSP.docx"

_NEXT_ID = 0xF000

TITLE = "ChromeRAG: A Learned Boilerplate Filter for Web RAG Ingestion"
AUTHORS = (
    "Bhargava Chary Peddapudi (Independent Researcher, Milpitas, California 95035, United States; "
    "ORCID: https://orcid.org/0009-0002-8523-8415); "
    "Corresponding email: pedapudibhargav@gmail.com"
)
KEYWORDS = (
    "retrieval-augmented generation; HTML extraction; boilerplate removal; "
    "main content extraction; Markdown; Python"
)
BOLD_LEAD, ITALIC_LEAD, LEAD_END = "\x01", "\x02", "\x03"

METADATA = {
    "C1": (
        "v0.1.7 (results are for v0.1.5, doi:10.5281/zenodo.24411402; v0.1.6 fixed chunks(); "
        "v0.1.7 makes site-model learning in batch opt-in; extraction output unchanged)"
    ),
    "C2": "https://github.com/pedapudibhargav/ChromeRAG/tree/v0.1.7",
    "C3": "MIT",
    "C4": "git",
    "C5": "Python ≥3.11; BeautifulSoup4, lxml, PyYAML, NumPy",
    "C6": (
        "Python ≥3.11 on macOS, Linux or Windows; CPU only. pip install chromerag "
        "(or pip install -e . from a clone). Optional extras: [baselines] and [dev] "
        "to reproduce the benchmark and run tests"
    ),
    "C7": "https://pedapudibhargav.github.io/ChromeRAG/ and repository README.md",
    "C8": "pedapudibhargav@gmail.com",
}

MAIN_SECTIONS = [
    "Motivation and significance",
    "Software description",
    "Illustrative examples",
    "Impact",
    "Conclusions",
]

# SoftareX preferred order (before Acknowledgements)
DECL_SECTIONS = [
    "CRediT author contribution statement",
    "Declaration of competing interest",
    "Funding",
    "Data availability",
    "Ethics statement",
    "Declaration of generative AI and AI-assisted technologies in the manuscript preparation process",
]

# Fallback bodies if a section is empty in the markdown parse
DECL_FALLBACKS: dict[str, str] = {
    "CRediT author contribution statement": (
        "Bhargava Chary Peddapudi: Conceptualization, Software, Methodology, "
        "Validation, Writing — original draft, Writing — review & editing."
    ),
    "Declaration of competing interest": (
        "The author declares that they have no known competing financial interests "
        "or personal relationships that could have appeared to influence the work "
        "reported in this paper."
    ),
    "Funding": (
        "This research did not receive any specific grant from funding agencies "
        "in the public, commercial, or not-for-profit sectors."
    ),
}

MONO = "Courier New"
FIG_MARKER = re.compile(r"^<!--\s*FIG\s*(\d+)\s*-->$")


def _fresh_hex_id() -> str:
    global _NEXT_ID
    _NEXT_ID += 1
    return f"{_NEXT_ID:08X}"


def _para_text(p: etree._Element) -> str:
    return "".join(t.text or "" for t in p.iter(f"{W}t")).strip()


def _ensure_ppr(p: etree._Element, style: str) -> etree._Element:
    pPr = p.find(f"{W}pPr")
    if pPr is None:
        pPr = etree.Element(f"{W}pPr")
        p.insert(0, pPr)
    for tag in (f"{W}numPr", f"{W}ind"):
        for el in list(pPr.findall(tag)):
            pPr.remove(el)
    ps = pPr.find(f"{W}pStyle")
    if ps is None:
        ps = etree.Element(f"{W}pStyle")
        pPr.insert(0, ps)  # schema order: pStyle must be the first child of pPr
    ps.set(f"{W}val", style)
    pPr.set(f"{W14}paraId", _fresh_hex_id())
    pPr.set(f"{W14}textId", _fresh_hex_id())
    return pPr


def _set_para(p: etree._Element, text: str, *, style: str) -> None:
    _ensure_ppr(p, style)
    pPr = p.find(f"{W}pPr")
    for child in list(p):
        if child is not pPr:
            p.remove(child)
    if text[:1] in (BOLD_LEAD, ITALIC_LEAD) and LEAD_END in text:
        lead, rest = text[1:].split(LEAD_END, 1)
        _add_run(p, lead, bold=text[0] == BOLD_LEAD, italic=text[0] == ITALIC_LEAD)
        _add_run(p, rest)
        return
    _add_run(p, text)


def _add_run(p: etree._Element, text: str, *, bold: bool = False, italic: bool = False) -> None:
    run = etree.SubElement(p, f"{W}r")
    if bold or italic:
        rpr = etree.SubElement(run, f"{W}rPr")
        etree.SubElement(rpr, f"{W}b" if bold else f"{W}i")
    t = etree.SubElement(run, f"{W}t")
    if text[:1].isspace() or text[-1:].isspace() or "  " in text:
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text


def _new_para(text: str, *, style: str) -> etree._Element:
    p = etree.Element(f"{W}p")
    _set_para(p, text, style=style)
    return p


def _strip_md(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return text.strip()


def _parse_expanded(path: Path) -> dict[str, list[tuple[str, str]]]:
    """Return {section_title: [(kind, text), ...]} kind in h2|h3|p|code|table."""
    raw = path.read_text(encoding="utf-8")
    # Drop front matter before first ## Abstract
    if "## Abstract" in raw:
        raw = raw[raw.index("## Abstract") :]
    # Drop word-count appendix
    if "## Word count estimate" in raw:
        raw = raw[: raw.index("## Word count estimate")]

    sections: dict[str, list[tuple[str, str]]] = {}
    current = None
    lines = raw.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
            i += 1
            continue
        if current is None:
            i += 1
            continue
        if line.startswith("### "):
            sections[current].append(("h3", line[4:].strip()))
            i += 1
            continue
        m = FIG_MARKER.match(line.strip())
        if m:
            sections[current].append(("fig", m.group(1)))
            i += 1
            continue
        if line.startswith("```"):
            buf: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1  # closing fence
            code = "\n".join(buf).strip()
            if code:
                sections[current].append(("code", code))
            continue
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\|[-:| ]+\|$", lines[i + 1].strip()):
            rows: list[str] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = lines[i].strip()
                if not re.match(r"^\|[-:| ]+\|$", row):
                    cells = [_strip_md(c.strip()) for c in row.strip("|").split("|")]
                    rows.append("\t".join(cells))
                i += 1
            if rows:
                sections[current].append(("table", "\n".join(rows)))
            continue
        if not line.strip() or line.strip() == "---":
            i += 1
            continue
        if line.startswith("**Keywords:**"):
            i += 1
            continue
        # Skip duplicate figure caption prose (figures are embedded with Word captions)
        if re.match(r"^\*\*Figure \d+", line) or re.match(r"^Figure \d+ —", _strip_md(line)):
            i += 1
            continue
        # Accumulate paragraph
        buf = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if (
                not nxt.strip()
                or nxt.startswith("#")
                or nxt.startswith("```")
                or nxt.strip().startswith("|")
                or nxt.strip() == "---"
            ):
                break
            buf.append(nxt)
            i += 1
        joined = " ".join(x.strip() for x in buf)
        lead = re.match(r"^(\*\*|\*)([^*]+?)\1\s+(.*)$", joined)
        if lead:  # keep run-in heads ("**Title.** text" / "*Stage 1: ...* text")
            marker = BOLD_LEAD if lead.group(1) == "**" else ITALIC_LEAD
            text = marker + _strip_md(lead.group(2)) + LEAD_END + " " + _strip_md(lead.group(3))
        else:
            text = _strip_md(joined)
        if text:
            sections[current].append(("p", text))
    return sections


def _find_heading(paras: list[etree._Element], title: str) -> etree._Element | None:
    for p in paras:
        t = _para_text(p)
        if t == title or (title in t and len(t) < len(title) + 8):
            return p
    return None


def _clear_until_next_heading(body: etree._Element, heading: etree._Element, stop_titles: set[str]) -> None:
    """Remove paragraphs after heading until a stop title (or table/sectPr)."""
    remove: list[etree._Element] = []
    el = heading.getnext()
    while el is not None:
        tag = etree.QName(el).localname
        if tag == "tbl":
            break
        if tag == "sectPr":
            break
        if tag == "p":
            t = _para_text(el)
            if t in stop_titles or any(t == s or t.startswith(s) for s in stop_titles if len(s) > 10 and t.startswith(s[:20])):
                # exact match preferred
                if t in stop_titles:
                    break
                if t in MAIN_SECTIONS or t in DECL_SECTIONS or t in {"Acknowledgements", "References", "Metadata"}:
                    break
            remove.append(el)
        el = el.getnext()
    for p in remove:
        body.remove(p)


def _mono_para(text: str) -> etree._Element:
    """Body-style paragraph whose run uses a monospace font (no style edits)."""
    p = _new_para(text or " ", style="Body")
    run = p.find(f"{W}r")
    rpr = etree.Element(f"{W}rPr")
    fonts = etree.SubElement(rpr, f"{W}rFonts")
    for attr in ("ascii", "hAnsi", "cs"):
        fonts.set(f"{W}{attr}", MONO)
    etree.SubElement(rpr, f"{W}sz").set(f"{W}val", "18")
    run.insert(0, rpr)
    spacing = etree.SubElement(p.find(f"{W}pPr"), f"{W}spacing")
    spacing.set(f"{W}before", "0")
    spacing.set(f"{W}after", "0")
    t = run.find(f"{W}t")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    return p


def _keep_next(p: etree._Element) -> None:
    """Ask Word to keep this paragraph on the same page as the next one."""
    pPr = p.find(f"{W}pPr")
    if pPr is None or pPr.find(f"{W}keepNext") is not None:
        return
    pPr.insert(1 if pPr.find(f"{W}pStyle") is not None else 0, etree.Element(f"{W}keepNext"))


# Elements that follow w:spacing inside w:pPr (schema order); spacing goes before the first of them.
_PPR_AFTER_SPACING = (
    "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
    "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange",
)
# Interval "[a, b]": a no-break space after the comma keeps it on one line in narrow table cells.
_INTERVAL = re.compile(r"\[([−+\-]?[\d.]+), ([−+\-]?[\d.]+)\]")
KEEP_TABLE_TOGETHER_MAX_ROWS = 8  # longer tables may break across pages; their header row repeats


def _set_spacing(p: etree._Element, **attrs: str) -> None:
    """Set w:spacing on a paragraph (schema position), replacing any earlier value."""
    pPr = p.find(f"{W}pPr")
    old = pPr.find(f"{W}spacing")
    if old is not None:
        pPr.remove(old)
    sp = etree.Element(f"{W}spacing")
    for key, value in attrs.items():
        sp.set(f"{W}{key}", value)
    for i, child in enumerate(pPr):
        if etree.QName(child).localname in _PPR_AFTER_SPACING:
            pPr.insert(i, sp)
            return
    pPr.append(sp)


def _compact_cell_para(p: etree._Element, *, size_half_points: int = 18) -> None:
    """Table cell paragraph: 0 pt before and after, single line spacing, 9 pt text."""
    _set_spacing(p, before="0", after="0", line="240", lineRule="auto")
    for run in p.findall(f"{W}r"):
        rpr = run.find(f"{W}rPr")
        if rpr is None:
            rpr = etree.Element(f"{W}rPr")
            run.insert(0, rpr)
        for tag in ("sz", "szCs"):
            for el in rpr.findall(f"{W}{tag}"):
                rpr.remove(el)
        # schema order inside rPr: ... b, i, ..., sz, szCs, ... (b and i are the only earlier children used here)
        etree.SubElement(rpr, f"{W}sz").set(f"{W}val", str(size_half_points))
        etree.SubElement(rpr, f"{W}szCs").set(f"{W}val", str(size_half_points))


def _column_widths(rows: list[list[str]], ncols: int, total: int = 9000) -> list[int]:
    """Widths in proportion to the longest cell text (with a floor), so interval columns get room."""
    longest = []
    for c in range(ncols):
        lens = [len(r[c]) if c < len(r) else 0 for r in rows]
        word = max((len(w) for r in rows if c < len(r) for w in r[c].split()), default=0)
        longest.append(max(10, min(word + 6, 40), min(max(lens), 32)))  # no word split across lines
    scale = total / sum(longest)
    widths = [int(x * scale) for x in longest]
    widths[-1] += total - sum(widths)
    return widths


_OPTION = re.compile(r"(?<![^\s(])--?[A-Za-z][A-Za-z0-9-]*")


def _nobreak_option_hyphens(p: etree._Element) -> None:
    """In table cells, keep command-line options such as --min-pages on one line.

    Word may break a line after any hyphen, which split "--" from "min-pages" in narrow
    columns. Hyphens inside option tokens become non-breaking hyphens (w:noBreakHyphen).
    """
    for run in p.findall(f"{W}r"):
        t = run.find(f"{W}t")
        if t is None or not t.text or not _OPTION.search(t.text):
            continue
        text, pos, pieces = t.text, 0, []
        for m in _OPTION.finditer(text):
            pieces.append(("t", text[pos:m.start()]))
            for part in re.split(r"(-)", m.group(0)):
                if part == "-":
                    pieces.append(("nbh", ""))
                elif part:
                    pieces.append(("t", part))
            pos = m.end()
        pieces.append(("t", text[pos:]))
        run.remove(t)
        for kind, val in pieces:
            if kind == "nbh":
                etree.SubElement(run, f"{W}noBreakHyphen")
            elif val:
                el = etree.SubElement(run, f"{W}t")
                el.text = val
                if val[:1].isspace() or val[-1:].isspace():
                    el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def _table(rows: list[list[str]]) -> etree._Element:
    """Plain Word table (horizontal rules only; no new table styles); compact 9 pt cells."""
    tbl = etree.Element(f"{W}tbl")
    tblPr = etree.SubElement(tbl, f"{W}tblPr")
    etree.SubElement(tblPr, f"{W}tblW").attrib.update({f"{W}w": "5000", f"{W}type": "pct"})
    borders = etree.SubElement(tblPr, f"{W}tblBorders")
    # Horizontal rules only (the journal asks for no vertical rules): top, bottom and one under the header row.
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):  # schema order
        el = etree.SubElement(borders, f"{W}{side}")
        if side in ("top", "bottom"):
            el.attrib.update({f"{W}val": "single", f"{W}sz": "8", f"{W}space": "0", f"{W}color": "808080"})
        else:
            el.set(f"{W}val", "nil")
    etree.SubElement(tblPr, f"{W}tblLayout").set(f"{W}type", "fixed")
    ncols = max(len(r) for r in rows)
    widths = _column_widths(rows, ncols)
    grid = etree.SubElement(tbl, f"{W}tblGrid")
    for wdt in widths:
        etree.SubElement(grid, f"{W}gridCol").set(f"{W}w", str(wdt))
    keep_together = len(rows) <= KEEP_TABLE_TOGETHER_MAX_ROWS
    for r_idx, cells in enumerate(rows):
        tr = etree.SubElement(tbl, f"{W}tr")
        trPr = etree.SubElement(tr, f"{W}trPr")
        etree.SubElement(trPr, f"{W}cantSplit")
        if r_idx == 0:
            etree.SubElement(trPr, f"{W}tblHeader")  # repeated on every page the table spans
        for c in range(ncols):
            tc = etree.SubElement(tr, f"{W}tc")
            tcPr = etree.SubElement(tc, f"{W}tcPr")
            etree.SubElement(tcPr, f"{W}tcW").attrib.update({f"{W}w": str(widths[c]), f"{W}type": "dxa"})
            if r_idx == 0:  # header rule
                etree.SubElement(etree.SubElement(tcPr, f"{W}tcBorders"), f"{W}bottom").attrib.update(
                    {f"{W}val": "single", f"{W}sz": "4", f"{W}space": "0", f"{W}color": "808080"}
                )
            text = _INTERVAL.sub("[\\1,\u00a0\\2]", cells[c] if c < len(cells) else "")
            text = re.sub(r"(\S) \[", "\\1\u00a0[", text)  # keep a value with its interval
            p = _new_para(text, style="Body")
            if r_idx == 0:
                rpr = etree.Element(f"{W}rPr")
                etree.SubElement(rpr, f"{W}b")
                p.find(f"{W}r").insert(0, rpr)
            _compact_cell_para(p)
            _nobreak_option_hyphens(p)
            # Short tables stay on one page; longer ones keep only the header with the first data row.
            if r_idx < len(rows) - 1 and (keep_together or r_idx == 0):
                _keep_next(p)
            tc.append(p)
    return tbl


def _insert_blocks_after(anchor: etree._Element, blocks: list[tuple[str, str]]) -> etree._Element:
    cur = anchor
    for kind, text in blocks:
        if kind == "h3":
            p = _new_para(text, style="Heading2")
        elif kind == "code":
            if cur.tag == f"{W}p":
                _keep_next(cur)  # the lead-in line stays with its code
            lines = text.split("\n")
            for i, line in enumerate(lines):
                p = _mono_para(line)
                if i < len(lines) - 1 and len(lines) <= 25:
                    _keep_next(p)  # short listings stay on one page
                cur.addnext(p)
                cur = p
            continue
        elif kind == "table":
            tbl = _table([row.split("\t") for row in text.split("\n")])
            if cur.tag == f"{W}p":
                _keep_next(cur)  # the "Table N." caption stays with its table
            cur.addnext(tbl)
            cur = tbl
            continue
        elif kind == "fig":
            img = _new_para(f"__FIG{text}_IMG__", style="Body")
            cap = _new_para(f"__FIG{text}_CAP__", style="Body")
            _keep_next(img)
            cur.addnext(img)
            img.addnext(cap)
            cur = cap
            continue
        else:
            p = _new_para(text, style="Body")
        cur.addnext(p)
        cur = p
    return cur


def _set_table_metadata(root: etree._Element) -> None:
    tbl = next(root.iter(f"{W}tbl"))
    # Fix third header to SoftareX wording if present
    first_row = tbl.find(f"{W}tr")
    if first_row is not None:
        cells = first_row.findall(f"{W}tc")
        if len(cells) >= 3:
            hdr = "".join(t.text or "" for t in cells[2].iter(f"{W}t")).strip()
            if "fill in" in hdr.lower():  # restore the template's own header text
                p = cells[2].find(f"{W}p")
                if p is not None:
                    _set_para(p, "Metadata", style="Body")
    for tr in tbl.findall(f"{W}tr"):
        cells = tr.findall(f"{W}tc")
        if len(cells) < 3:
            continue
        key = "".join(t.text or "" for t in cells[0].iter(f"{W}t")).strip()
        if key not in METADATA:
            continue
        p = cells[2].find(f"{W}p")
        if p is None:
            p = etree.SubElement(cells[2], f"{W}p")
        _set_para(p, METADATA[key], style="Body")


def _remove_bookmarks(root: etree._Element) -> None:
    for tag in (f"{W}bookmarkStart", f"{W}bookmarkEnd", f"{W}proofErr"):
        for el in list(root.findall(f".//{tag}")):
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)


def _delete_front_matter(body: etree._Element) -> None:
    paras = list(body.findall(f"{W}p"))
    sep_idx = None
    for i, p in enumerate(paras):
        t = _para_text(p)
        if (t.startswith("- - -") or (t.count("-") > 40 and "Title" not in t)) and i < 25:
            sep_idx = i
            break
    if sep_idx is None:
        raise RuntimeError("Template separator not found")
    for p in paras[: sep_idx + 1]:
        body.remove(p)


def _write_document(path: Path, tree: etree._ElementTree) -> None:
    tree.write(str(path), xml_declaration=True, encoding="UTF-8", standalone=True)
    text = path.read_text(encoding="utf-8")
    if text.startswith("<?xml"):
        text = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + text.split("?>", 1)[1].lstrip("\n")
    path.write_text(text, encoding="utf-8")


PAPER_TITLE = "ChromeRAG: A Learned Boilerplate Filter for Web RAG Ingestion"
PAPER_AUTHOR = "Bhargava Chary Peddapudi"


def _set_document_properties(work: Path) -> None:
    """Replace the template's own metadata (Elsevier staff names, template title, company)."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core = work / "docProps" / "core.xml"
    if core.exists():
        xml = core.read_text(encoding="utf-8")
        for tag, value in (
            ("dc:title", PAPER_TITLE),
            ("dc:creator", PAPER_AUTHOR),
            ("cp:lastModifiedBy", PAPER_AUTHOR),
            ("dcterms:created", now),
            ("dcterms:modified", now),
        ):
            xml = re.sub(rf"(<{tag}\b[^>]*>)[^<]*(</{tag}>)", rf"\g<1>{value}\g<2>", xml)
        xml = re.sub(r"<cp:revision>[^<]*</cp:revision>", "<cp:revision>1</cp:revision>", xml)
        core.write_text(xml, encoding="utf-8")
    app = work / "docProps" / "app.xml"
    if app.exists():
        xml = app.read_text(encoding="utf-8")
        xml = re.sub(r"<(Company|Manager)>[^<]*</\1>", r"<\1></\1>", xml)
        app.write_text(xml, encoding="utf-8")


def main() -> None:
    if not TEMPLATE.exists():
        raise SystemExit(f"Missing template: {TEMPLATE}")
    if not EXPANDED.exists():
        raise SystemExit(f"Missing expanded manuscript: {EXPANDED}")

    sections = _parse_expanded(EXPANDED)
    abstract_blocks = sections.get("Abstract", [])
    abstract = next((t for k, t in abstract_blocks if k == "p"), "")
    if not abstract:
        raise SystemExit("Abstract missing in SOFTWAREX_EXPANDED.md")

    work = ROOT / "papers" / "softwarex" / "_docx_work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    with zipfile.ZipFile(TEMPLATE) as zf:
        zf.extractall(work)

    doc_xml = work / "word" / "document.xml"
    tree = etree.parse(str(doc_xml))
    root = tree.getroot()
    body = root.find(f"{W}body")
    assert body is not None

    _remove_bookmarks(root)
    _delete_front_matter(body)

    paras = list(body.findall(f"{W}p"))
    title_p = next(p for p in paras if "Title (Name of your software" in _para_text(p))
    _set_para(title_p, TITLE, style="Heading1")
    authors_p = next(p for p in paras if "Names of authors" in _para_text(p))
    _set_para(authors_p, AUTHORS, style="Body")

    abs_h = _find_heading(paras, "Abstract")
    assert abs_h is not None
    ca = next(p for p in paras if "ca. 100 words" in _para_text(p) or "(ca." in _para_text(p))
    _set_para(ca, abstract, style="Body")
    six = next((p for p in paras if "Your main body of text (Sections 1-5" in _para_text(p)), None)
    if six is not None:
        body.remove(six)

    for p in list(body.findall(f"{W}p")):
        t = _para_text(p)
        if "maximum of six" in t or t == "(maximum of six)":
            _set_para(p, KEYWORDS, style="Body")

    meta_instr = next(
        (p for p in body.findall(f"{W}p") if "This ancillary data table is required" in _para_text(p)),
        None,
    )
    if meta_instr is not None:
        body.remove(meta_instr)
    _set_table_metadata(root)

    # Remove empty leftovers around front matter
    for p in list(body.findall(f"{W}p")):
        if _para_text(p) == "" and p.find(f".//{W}drawing") is None:
            # keep nothing empty at this stage
            body.remove(p)

    stop_all = set(MAIN_SECTIONS + DECL_SECTIONS + ["Acknowledgements", "References", "Metadata"])

    # Fill five main sections from expanded manuscript
    for section in MAIN_SECTIONS:
        paras = list(body.findall(f"{W}p"))
        h = _find_heading(paras, section)
        if h is None:
            raise RuntimeError(f"Missing heading {section!r} in template")
        _set_para(h, section, style="Heading1")
        _clear_until_next_heading(body, h, stop_all - {section})
        blocks = sections.get(section, [])
        if not blocks:
            raise RuntimeError(f"No content for {section} in SOFTWAREX_EXPANDED.md")
        _insert_blocks_after(h, blocks)

    # Ensure Impact heading style after figure inserts
    impact_h = _find_heading(list(body.findall(f"{W}p")), "Impact")
    if impact_h is not None:
        _set_para(impact_h, "Impact", style="Heading1")

    # After Conclusions, insert declaration sections before Acknowledgements.
    # SoftareX OSP templates may already contain some of these headings — remove
    # any existing declaration/ack/refs tail and rebuild cleanly.
    ack = _find_heading(list(body.findall(f"{W}p")), "Acknowledgements")
    ref_h = _find_heading(list(body.findall(f"{W}p")), "References")
    # Drop any pre-existing declaration headings and their bodies between
    # Conclusions content and Acknowledgements/References.
    stop_after_conc = set(DECL_SECTIONS) | {"Acknowledgements", "References"}
    conc_h = _find_heading(list(body.findall(f"{W}p")), "Conclusions")
    assert conc_h is not None
    # Remove everything after conclusions content until Acknowledgements/References
    # (template placeholders + any prior bad inserts). Keep Conclusions body.
    el = conc_h.getnext()
    while el is not None:
        nxt = el.getnext()
        tag = etree.QName(el).localname
        if tag == "sectPr":
            break
        if tag == "p":
            t = _para_text(el)
            if t in {"Acknowledgements", "References"}:
                break
            # Remove leftover template declaration headings and any orphan paras
            # that appear after Conclusions once we hit the first decl/ack/ref title,
            # OR remove known decl titles anywhere after conclusions.
            if t in stop_after_conc or t.startswith("Declaration of") or t.startswith("CRediT"):
                # From this point, remove until Ack/Refs (exclusive)
                while el is not None:
                    nxt2 = el.getnext()
                    if etree.QName(el).localname == "p" and _para_text(el) in {
                        "Acknowledgements",
                        "References",
                    }:
                        break
                    if etree.QName(el).localname == "sectPr":
                        break
                    body.remove(el)
                    el = nxt2
                break
        el = nxt

    ack = _find_heading(list(body.findall(f"{W}p")), "Acknowledgements")
    insert_before = ack if ack is not None else _find_heading(
        list(body.findall(f"{W}p")), "References"
    )
    assert insert_before is not None

    # Insert in reverse SoftareX order with a moving cursor so each new section
    # lands before the previous one, with heading immediately above its body.
    cursor = insert_before
    for decl_title in reversed(DECL_SECTIONS):
        blocks = sections.get(decl_title, [])
        body_paras = [t for k, t in blocks if k == "p"]
        if not body_paras and decl_title in DECL_FALLBACKS:
            body_paras = [DECL_FALLBACKS[decl_title]]
        if not body_paras:
            raise RuntimeError(f"No content for declaration {decl_title!r}")
        for text in reversed(body_paras):
            p = _new_para(text, style="Body")
            cursor.addprevious(p)
            cursor = p
        h = _new_para(decl_title, style="Heading1")
        cursor.addprevious(h)
        cursor = h

    # Acknowledgements
    paras = list(body.findall(f"{W}p"))
    ack = _find_heading(paras, "Acknowledgements")
    if ack is not None:
        _set_para(ack, "Acknowledgements", style="Heading1")
        _clear_until_next_heading(body, ack, {"References"})
        ack_paras = [t for k, t in sections.get("Acknowledgements", []) if k == "p"] or ["None."]
        cur = ack
        for text in ack_paras:
            p = _new_para(text, style="Body")
            cur.addnext(p)
            cur = p

    # References
    paras = list(body.findall(f"{W}p"))
    ref_h = _find_heading(paras, "References")
    assert ref_h is not None
    _set_para(ref_h, "References", style="Heading1")
    _clear_until_next_heading(body, ref_h, set())
    # Also remove trailing reminders after references
    el = ref_h.getnext()
    while el is not None and etree.QName(el).localname == "p":
        nxt = el.getnext()
        t = _para_text(el)
        if "Reminder:" in t or t == "Thank you!" or "including this paragraph" in t:
            body.remove(el)
        el = nxt

    ref_blocks = sections.get("References", [])
    ref_texts = [t for k, t in ref_blocks if k == "p"]
    # Also split numbered list if one blob
    if len(ref_texts) == 1 and re.search(r"\n\d+\.\s", ref_texts[0]):
        ref_texts = [x.strip() for x in re.split(r"\n(?=\d+\.\s)", ref_texts[0]) if x.strip()]
    # Parse original md numbered refs from file if needed
    if len(ref_texts) < 6:
        ref_section = EXPANDED.read_text(encoding="utf-8")
        m = re.search(r"## References\n\n(.*?)(?:\n---|\n## Word count)", ref_section, re.S)
        if m:
            raw_refs = m.group(1).strip()
            ref_texts = []
            for line in raw_refs.splitlines():
                line = line.strip()
                if re.match(r"^\d+\.\s", line):
                    ref_texts.append(_strip_md(line))
                elif ref_texts and line:
                    ref_texts[-1] += " " + _strip_md(line)

    cur = ref_h
    for text in ref_texts:
        p = _new_para(text, style="Body")
        cur.addnext(p)
        cur = p

    # One spacing for every section heading: the template gives some headings 24 pt before (style) and
    # others 0 pt, which shows as a blank line before Impact and the declarations.
    for p in body.findall(f"{W}p"):
        ps = p.find(f"{W}pPr/{W}pStyle")
        if ps is not None and ps.get(f"{W}val") == "Heading1":
            _set_spacing(p, before="0", line="240", lineRule="auto")
    # Code metadata table: compact cells as in the other tables (template text size kept).
    meta_tbl = next(root.iter(f"{W}tbl"))
    for p in meta_tbl.iter(f"{W}p"):
        if p.find(f"{W}pPr") is None:
            p.insert(0, etree.Element(f"{W}pPr"))  # keep the template's own cell style
        _set_spacing(p, before="0", after="0", line="240", lineRule="auto")

    # Final empty cleanup (keep figure placeholders)
    for p in list(body.findall(f"{W}p")):
        t = _para_text(p)
        if t == "" and p.find(f".//{W}drawing") is None:
            body.remove(p)

    # A little air between each table's bottom rule and the text that follows it. Word ignores
    # space-before on the paragraph right after a table, so add a 6 pt spacer without a line number.
    for tbl in body.findall(f"{W}tbl"):
        spacer = etree.Element(f"{W}p")
        ppr = etree.SubElement(spacer, f"{W}pPr")
        etree.SubElement(ppr, f"{W}suppressLineNumbers")
        sp = etree.SubElement(ppr, f"{W}spacing")
        sp.set(f"{W}before", "0")
        sp.set(f"{W}after", "0")
        sp.set(f"{W}line", "120")
        sp.set(f"{W}lineRule", "exact")
        tbl.addnext(spacer)

    # Number the main sections as the template does (numbering list 1: "1.", "1.1."),
    # so that "Section 3.5" in the text and the response letter resolves.
    numbered = ("Motivation and significance", "Software description", "Illustrative examples", "Impact", "Conclusions")
    before_num = {f"{W}{t}" for t in ("pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl")}
    in_main = False
    for p in body.findall(f"{W}p"):
        ps = p.find(f"{W}pPr/{W}pStyle")
        style = ps.get(f"{W}val") if ps is not None else ""
        if style not in ("Heading1", "Heading2"):
            continue
        text = _para_text(p)
        if style == "Heading1":
            in_main = text in numbered
            level = 0 if in_main else None
        else:
            level = 1 if in_main else None
        if level is None:
            continue
        pPr = p.find(f"{W}pPr")
        num = etree.Element(f"{W}numPr")
        etree.SubElement(num, f"{W}ilvl").set(f"{W}val", str(level))
        etree.SubElement(num, f"{W}numId").set(f"{W}val", "1")
        pos = 0
        for i, child in enumerate(pPr):
            if child.tag in before_num:
                pos = i + 1
        pPr.insert(pos, num)

    for el in root.iter():
        for attr in list(el.attrib):
            local = etree.QName(attr).localname if attr.startswith("{") else attr
            if local.lower().startswith("rsid"):
                del el.attrib[attr]
    for pPr in root.findall(f".//{W}pPr"):
        pPr.set(f"{W14}paraId", _fresh_hex_id())
        pPr.set(f"{W14}textId", _fresh_hex_id())

    _write_document(doc_xml, tree)
    _set_document_properties(work)
    if OUT.exists():
        OUT.unlink()
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in work.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(work).as_posix())
    shutil.rmtree(work)

    # Report
    z = zipfile.ZipFile(OUT)
    doc = etree.fromstring(z.read("word/document.xml"))
    texts = [
        "".join(t.text or "" for t in p.iter(f"{W}t")).strip()
        for p in doc.find(f"{W}body").findall(f"{W}p")
    ]
    counted = [abstract] + [
        t for sec in MAIN_SECTIONS for k, t in sections.get(sec, []) if k in {"p", "h3"}
    ]
    words = sum(len(re.findall(r"\b[\w']+\b", t)) for t in counted)
    figs = sum(1 for t in texts if t.startswith("__FIG") and t.endswith("_IMG__"))
    print(f"Wrote {OUT}")
    print(f"  words (abstract + five main sections, excl. tables/code/captions): {words}")
    print(f"  fig placeholders: {figs}")
    for needle in MAIN_SECTIONS + DECL_SECTIONS[:1] + ["References"]:
        print(f"  has {needle!r}:", any(t == needle for t in texts))


if __name__ == "__main__":
    main()
