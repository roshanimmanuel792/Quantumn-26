"""Build report/Team24_QC_Report.docx and .pdf from report/report.md inside the course template.

Single source of truth: report/report.md (prose) + results/*/summary.csv (generated tables).
Two passes: build -> PDF via Word -> read the page of each chapter -> fill the CONTENTS table -> PDF again.
"""
import copy
import csv
import re
import subprocess
import sys
from pathlib import Path

import docx
import docx.text.paragraph
import pymupdf
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "report"
TEMPLATE = ROOT / "QC Report.docx"
OUT_DOCX = REPORT / "Team24_QC_Report.docx"
OUT_PDF = REPORT / "Team24_QC_Report.pdf"
TEXT_WIDTH = Inches(8.268 - 2 * 1.25)  # A4 body section, 1.25" margins (from the template)
BODY_FONT, CODE_FONT = "Times New Roman", "Consolas"

TEAM = [("RAGHAV GANAPATHY R V", "URK24CS1280"), ("ROSHAN IMMANUEL E", "URK24CS1268")]
FACULTY = "Dr Daniel Madan Raja S"
SPACERS_TO_DROP = 4  # course instructor named in Team 24.pdf
# CONTENTS rows: (title shown, heading text in report.md)
CONTENTS = [("Abstract", "Abstract"),
            ("Quantum Concepts & Principles", "Chapter 1. Quantum Concepts and Principles"),
            ("Quantum Circuit / Gate Design", "Chapter 2. Quantum Circuit and Gate Design"),
            ("Quantum-Classical Algorithm Analysis", "Chapter 3. Quantum–Classical Algorithm Analysis"),
            ("Implementation Details", "Chapter 4. Implementation Details"),
            ("Results, Validation & Interpretation", "Chapter 5. Results, Validation and Interpretation"),
            ("Conclusion", "Chapter 6. Conclusion"),
            ("References", "References"),
            ("Certification", "Certification: IBM Quantum Business Foundations"),
            ("Appendices", "Appendix A. Reproducing the results")]


# ---------- styles ----------
def ensure_styles(d):
    def style(name, size, bold=False, italic=False, font=BODY_FONT, outline=None, before=0, after=6,
              align=None, keep_next=False):
        try:
            st = d.styles[name]
        except KeyError:
            st = d.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = None
        f = st.font
        f.name, f.size, f.bold, f.italic = font, Pt(size), bold, italic
        f.color.rgb = RGBColor(0, 0, 0)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), font)
        pf = st.paragraph_format
        pf.space_before, pf.space_after, pf.line_spacing = Pt(before), Pt(after), 1.0
        pf.keep_with_next = keep_next
        if align is not None:
            pf.alignment = align
        if outline is not None:
            ppr = st.element.get_or_add_pPr()
            lvl = OxmlElement("w:outlineLvl")
            lvl.set(qn("w:val"), str(outline))
            ppr.append(lvl)
        return st

    style("Report Body", 12, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    style("Heading 1", 14, bold=True, outline=0, after=12, keep_next=True)
    style("Heading 2", 12, bold=True, outline=1, before=12, after=6, keep_next=True)
    style("Heading 3", 12, bold=True, italic=True, outline=2, before=6, after=4, keep_next=True)
    style("Report Caption", 10, italic=True, after=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    style("Report Code", 8.5, font=CODE_FONT, after=0)
    style("Report Table", 9, after=0, align=WD_ALIGN_PARAGRAPH.LEFT)
    style("Report Figure", 12, after=4, align=WD_ALIGN_PARAGRAPH.CENTER, keep_next=True)


# ---------- inline markdown ----------
INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*)")
SUBSUP = re.compile(r"_\{([^}]*)\}|(?<=\w)_([A-Za-z0-9])(?![A-Za-z0-9_])|\^\{([^}]*)\}")


def add_runs(p, text, bold=False, italic=False, size=None):
    text = text.replace("\\|", "|")
    for tok in INLINE.split(text):
        if not tok:
            continue
        if tok.startswith("`"):
            r = p.add_run(tok[1:-1])
            r.font.name, r.bold, r.italic = CODE_FONT, bold, italic
            r.font.size = Pt((size or 12) - 1.5)
            continue
        b, i, inner = bold, italic, tok
        if tok.startswith("**"):
            b, inner = True, tok[2:-2]
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            i, inner = True, tok[1:-1]
        pos = 0
        for m in SUBSUP.finditer(inner):
            _run(p, inner[pos:m.start()], b, i, size)
            sub = m.group(1) if m.group(1) is not None else m.group(2)
            r = _run(p, sub if sub is not None else m.group(3), b, i, size)
            if r is not None:
                if sub is not None:
                    r.font.subscript = True
                else:
                    r.font.superscript = True
            pos = m.end()
        _run(p, inner[pos:], b, i, size)


def _run(p, text, bold, italic, size):
    if not text:
        return None
    r = p.add_run(text)
    r.bold, r.italic = bold or None, italic or None
    if size:
        r.font.size = Pt(size)
    return r


# ---------- block builders ----------
class Builder:
    def __init__(self, d, bullet_numid):
        self.d, self.bullet_numid = d, bullet_numid

    def para(self, text, style="Report Body"):
        p = self.d.add_paragraph(style=style)
        add_runs(p, text)
        return p

    def heading(self, level, text):
        p = self.d.add_paragraph(style=f"Heading {level}")
        if level == 1:
            p.paragraph_format.page_break_before = True
        add_runs(p, text)

    def bullet(self, text, level=0):
        p = self.para(text)
        p.paragraph_format.space_after = Pt(3)
        numpr = p._p.get_or_add_pPr().get_or_add_numPr()  # inserted in schema order
        numpr.get_or_add_ilvl().val = level
        numpr.get_or_add_numId().val = self.bullet_numid

    def numbered(self, n, text):
        p = self.d.add_paragraph(style="Report Body")
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.space_after = Pt(3)
        p.add_run(f"{n}.\t")
        add_runs(p, text)

    def caption(self, text):
        self.para(text, "Report Caption")

    def image(self, path):
        p = self.d.add_paragraph(style="Report Figure")
        p.add_run().add_picture(str(path), width=TEXT_WIDTH)

    def code(self, lines, size=None):
        p = self.d.add_paragraph(style="Report Code")
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"), shd.set(qn("w:color"), "auto"), shd.set(qn("w:fill"), "F2F2F2")
        p._p.get_or_add_pPr().append(shd)
        for k, line in enumerate(lines):
            r = p.add_run(line.replace("\t", "    "))
            if size:
                r.font.size = Pt(size)
            if k < len(lines) - 1:
                r.add_break(WD_BREAK.LINE)
        p.paragraph_format.space_after = Pt(8)

    def table(self, header, rows, widths=None):
        t = self.d.add_table(rows=1 + len(rows), cols=len(header))
        t.style = self.d.styles["Table Grid"]
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        widths = widths or _auto_widths([header] + rows)
        for ri, row in enumerate([header] + rows):
            for ci, text in enumerate(row):
                cell = t.cell(ri, ci)
                cell.width = widths[ci]
                p = cell.paragraphs[0]
                p.style = self.d.styles["Report Table"]
                add_runs(p, text, bold=(ri == 0), size=9)
                if ri == 0:
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear"), shd.set(qn("w:color"), "auto"), shd.set(qn("w:fill"), "D9E2F3")
                    cell._tc.get_or_add_tcPr().append(shd)
        trpr = t.rows[0]._tr.get_or_add_trPr()
        hdr = OxmlElement("w:tblHeader")
        hdr.set(qn("w:val"), "true")
        trpr.append(hdr)
        self.d.add_paragraph(style="Report Body").paragraph_format.space_after = Pt(2)


def _auto_widths(rows):
    n = len(rows[0])
    lens = [max(min(len(re.sub(r"[*`\\]", "", r[c])), 60) for r in rows) + 4 for c in range(n)]
    total = sum(lens)
    return [int(TEXT_WIDTH * l / total) for l in lens]


# ---------- generated tables (from results/) ----------
def load(exp):
    return list(csv.DictReader(open(ROOT / "results" / exp / "summary.csv")))


NAMES = {"majority": "majority (data only)", "last_round": "last-round lookup", "mwpm_history": "MWPM over history",
         "ml_history": "exact ML over history", "physical_baseline": "unencoded qubit"}


def table_e1(b):
    rows = [[r["rounds"], NAMES[r["decoder"]], f"{float(r['P_s']):.5f}",
             f"[{float(r['P_s_lo95']):.5f}, {float(r['P_s_hi95']):.5f}]", f"{float(r['P_L']):.2e}",
             f"{r['failures']}/{r['shots']}"]
            for r in load("E1") if r["decoder"] in NAMES]
    b.table(["Rounds", "Decoder", "P_{s}", "95% CI of P_{s}", "P_{L}", "failures/shots"], rows)


def table_e0(b):
    rows = [[r["mode"], r["rounds"], r["fault_sites"], r["graphlike_distance"], r["raw_failures"],
             r["majority_failures"], r["last_round_failures"], r["mwpm_history_failures"], r["ml_history_failures"]]
            for r in load("E0")]
    b.table(["Mode", "Rounds", "Fault sites", "Stim distance", "raw", "majority", "last-round", "MWPM", "ML"], rows)


def table_e7(b):
    rows = []
    e7 = load("E7")
    for model, label in (("uniform", "uniform (idle = p)"), ("idle_light", "idle-light (idle = p/10)")):
        for r in ("1", "2", "3"):
            cell = {}
            for dec in ("extraction+ml_history", "no_extraction+majority"):
                x = next(x for x in e7 if x["model"] == model and x["rounds"] == r and x["decoder"] == dec)
                cell[dec] = (float(x["P_L"]), 1 - float(x["P_s_hi95"]), 1 - float(x["P_s_lo95"]))
            ext, none = cell["extraction+ml_history"], cell["no_extraction+majority"]
            better = "extraction" if ext[2] < none[1] else "no extraction" if none[2] < ext[1] else "no clear difference"
            fmt = lambda v: f"{v[0]:.2e} [{v[1]:.2e}, {v[2]:.2e}]"
            rows.append([label, r, fmt(ext), fmt(none), better])
    b.table(["Noise model (p = 0.01)", "Rounds", "Extraction + ML: P_{L} [95% CI]",
             "No extraction: P_{L} [95% CI]", "Lower error"], rows)


GENERATED = {"E1": table_e1, "E0": table_e0, "E7": table_e7}


# ---------- markdown -> blocks ----------
def render_markdown(b, md):
    lines = md.splitlines()
    i, para = 0, []

    def flush():
        if para:
            b.para(" ".join(para))
            para.clear()

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("```"):
            flush()
            j = i + 1
            while not lines[j].strip().startswith("```"):
                j += 1
            b.code(lines[i + 1:j], size=8)
            i = j
        elif m := re.match(r"^(#{1,3}) (.*)", s):
            flush()
            b.heading(len(m.group(1)), m.group(2))
        elif m := re.match(r"^!\[[^\]]*\]\(([^)]+)\)$", s):
            flush()
            b.image((REPORT / m.group(1)).resolve())
        elif m := re.match(r"^<!-- TABLE: (\w+) -->$", s):
            flush()
            GENERATED[m.group(1)](b)
        elif m := re.match(r"^<!-- SOURCE: (\S+) -->$", s):
            flush()
            b.heading(3, m.group(1))
            b.code((ROOT / m.group(1)).read_text(encoding="utf-8").splitlines(), size=7.5)
        elif s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            flush()
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            cells = [[c.strip() for c in re.split(r"(?<!\\)\|", row)[1:-1]] for row in block]
            b.table(cells[0], [c for c in cells[2:]])
            continue
        elif m := re.match(r"^(\s*)- (.*)", line):
            flush()
            b.bullet(m.group(2), level=1 if len(m.group(1)) >= 2 else 0)
        elif m := re.match(r"^(\d+)\. (.*)", s):
            flush()
            b.numbered(m.group(1), m.group(2))
        elif re.match(r"^\*(Figure|Table) .*\*$", s):
            flush()
            b.caption(s[1:-1])
        else:
            para.append(s)
        i += 1
    flush()


# ---------- template filling ----------
def replace_in_runs(p, old, new_values):
    """Replace successive occurrences of `old` (each inside one run) with the given values."""
    vals = iter(new_values)
    for r in p.runs:
        while old in r.text:
            r.text = r.text.replace(old, next(vals), 1)


def fill_template(page_of=None):
    d = docx.Document(str(TEMPLATE))
    body = d.element.body
    ps = d.paragraphs
    name_p = next(p for p in ps if "<NAME IN CAPS>" in p.text)
    replace_in_runs(name_p, "<NAME IN CAPS>", [n for n, _ in TEAM])
    reg_p = next(p for p in ps if "<REGISTER NO>" in p.text)
    replace_in_runs(reg_p, "<REGISTER NO>", [r for _, r in TEAM])
    fac = next(p for p in ps if p.text.strip() == "Course Faculty:")
    fac.runs[-1].text = fac.runs[-1].text + " " + FACULTY

    # CONTENTS table: number the rows, add References/Appendices rows, fill page numbers
    toc = d.tables[0]
    template_row = toc.rows[-1]._tr
    for _ in range(len(CONTENTS) - (len(toc.rows) - 1)):
        template_row.addnext(copy.deepcopy(template_row))
        template_row = template_row.getnext()
    for k, (title, heading) in enumerate(CONTENTS, start=1):
        row = toc.rows[k]
        for c, text in enumerate((str(k), title, str(page_of[heading]) if page_of else "")):
            p = row.cells[c].paragraphs[0]
            if p.runs:
                p.runs[0].text = text
                for r in p.runs[1:]:
                    r.text = ""
            else:
                p.add_run(text)

    # the template reaches the evaluation sheet by padding with empty lines; with two extra CONTENTS rows they
    # spill onto the next page, so replace them with an explicit page break before the sheet's logo
    for el in list(toc._tbl.itersiblings()):
        if el.findall(".//" + qn("w:drawing")):
            docx.text.paragraph.Paragraph(el, d).paragraph_format.page_break_before = True
            break
        assert el.tag == qn("w:p") and not "".join(el.itertext()).strip(), "unexpected content after CONTENTS"
        body.remove(el)

    # remove the outline guidance (everything after "Signature of the Course Faculty")
    sig = next(p for p in ps if "Signature of the Course Faculty" in p.text)._p
    # the page-number footer added below takes space; drop spacer lines so the signature stays on its page
    spacers = [el for el in sig.itersiblings(preceding=True) if el.tag == qn("w:p")][:SPACERS_TO_DROP]
    for el in spacers:
        assert not "".join(el.itertext()).strip() and not el.findall(".//" + qn("w:drawing")), "not a spacer"
        body.remove(el)
    for el in list(sig.itersiblings()):
        if el.tag != qn("w:sectPr"):
            body.remove(el)
    bullet_numid = next(p for p in docx.Document(str(TEMPLATE)).paragraphs
                        if p.text.strip() == "Introduction and problem statement")._p.pPr.numPr.numId.val

    # page numbers in the body section footer (the cover stays unnumbered)
    sec = d.sections[-1]
    sec.footer.is_linked_to_previous = False
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    fp._p.append(fld)

    ensure_styles(d)
    b = Builder(d, bullet_numid)
    render_markdown(b, (REPORT / "report.md").read_text(encoding="utf-8"))
    d.core_properties.title = "Repeated Syndrome Extraction in Noisy Quantum Circuits"
    d.core_properties.author = "Team 24: Raghav Ganapathy R V, Roshan Immanuel E"
    d.save(str(OUT_DOCX))


def to_pdf():
    subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / "docx_to_pdf.ps1"),
                    str(OUT_DOCX), str(OUT_PDF)], check=True, timeout=600)


def heading_pages():
    doc = pymupdf.open(str(OUT_PDF))
    found = {}
    for _, heading in CONTENTS:
        key = heading[:40]
        for pno in range(3, len(doc)):  # pages 1-3 are cover, contents and the evaluation sheet
            text = " ".join(doc[pno].get_text().split())
            if text.startswith(key) or f" {key}" in text[:200]:
                found[heading] = pno + 1
                break
        else:
            raise SystemExit(f"heading not found in PDF: {heading!r}")
    return found


def render_certificates():
    for src, name in (("RAGHAV CETIFICATE.pdf", "raghav"), ("certificate.pdf", "roshan")):
        pymupdf.open(str(ROOT / src))[0].get_pixmap(dpi=200).save(str(ROOT / "figures" / f"certificate_{name}.png"))


if __name__ == "__main__":
    render_certificates()
    fill_template()
    to_pdf()
    pages = heading_pages()
    fill_template(pages)
    to_pdf()
    assert heading_pages() == pages, "page numbers moved after filling the contents table"
    print("pages:", pages)
    print("wrote", OUT_DOCX, "and", OUT_PDF, f"({len(pymupdf.open(str(OUT_PDF)))} pages)")
