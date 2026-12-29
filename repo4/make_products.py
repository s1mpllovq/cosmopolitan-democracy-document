# -*- coding: utf-8 -*-
"""make_products.py — продукты релиза 4.0-пр-ред.10:
  * «Документ решения» — ОДИН файл в стиле Think Tank (основной цвет #4bc8dc);
  * «Техприложение» — dark и print версии (тема задаётся аргументом).
Остальные цветные версии «Документа решения» удалены (задача 3, 4.0-пр-ред.10).
"""
import io
import json
import os
import sys
import zipfile
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'out326')
BG = '0B0D10'; SURF = '14181F'; TEXT = 'E8ECF2'; MUTED = '9AA6B5'
ACCENT = '4DA3FF'; HEADER = '123A5A'; BORDER = '2A3442'

# Think Tank palette (4.0-пр-ред.10): основной цвет #4bc8dc на белом; тёмные производные — для контраста
TT = {
    'bg': 'FFFFFF', 'text': '1A1A1A', 'muted': '5A6472',
    'primary': '4BC8DC', 'primary_dark': '0B5E6B', 'primary_ink': '0B2A30',
    'tint': 'EAF8FB', 'alt': 'F3FBFD', 'rule': 'B8E3EA',
}

HEADER_TEXT = 'FFFFFF'
BUILD_LABEL = '4.0-пр-ред.10'


def set_theme(theme):
    global BG, SURF, TEXT, MUTED, ACCENT, HEADER, BORDER, HEADER_TEXT
    if theme == 'light':
        BG = 'FFFFFF'; SURF = 'F5F7FA'; TEXT = '1A1A1A'; MUTED = '5A6472'
        ACCENT = '1F5FBF'; HEADER = 'DCE6F1'; BORDER = 'C9D2DC'; HEADER_TEXT = '1A1A1A'
    else:
        BG = '0B0D10'; SURF = '14181F'; TEXT = 'E8ECF2'; MUTED = '9AA6B5'
        ACCENT = '4DA3FF'; HEADER = '123A5A'; BORDER = '2A3442'; HEADER_TEXT = 'FFFFFF'


W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn('w:shd')):
        tcPr.remove(old)
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear'); shd.set(qn('w:color'), 'auto'); shd.set(qn('w:fill'), fill)
    tcPr.append(shd)


def set_cell_borders(cell, color, sz=4):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement('w:tcBorders')
    for side in ('top', 'left', 'bottom', 'right'):
        el = OxmlElement('w:' + side)
        el.set(qn('w:val'), 'single'); el.set(qn('w:sz'), str(sz))
        el.set(qn('w:space'), '0'); el.set(qn('w:color'), color)
        borders.append(el)
    tcPr.append(borders)


def set_cell_margins(cell, top=60, bottom=60, left=90, right=90):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement('w:tcMar')
    for k, v in (('top', top), ('bottom', bottom), ('left', left), ('right', right)):
        el = OxmlElement('w:' + k)
        el.set(qn('w:w'), str(v)); el.set(qn('w:type'), 'dxa')
        mar.append(el)
    tcPr.append(mar)


def set_para_shading(p, fill):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear'); shd.set(qn('w:color'), 'auto'); shd.set(qn('w:fill'), fill)
    pPr.append(shd)


def set_para_border(p, side='left', color='4BC8DC', sz=18, space=6):
    pPr = p._p.get_or_add_pPr()
    pbdr = pPr.find(qn('w:pBdr'))
    if pbdr is None:
        pbdr = OxmlElement('w:pBdr')
        pPr.append(pbdr)
    el = OxmlElement('w:' + side)
    el.set(qn('w:val'), 'single'); el.set(qn('w:sz'), str(sz))
    el.set(qn('w:space'), str(space)); el.set(qn('w:color'), color)
    pbdr.append(el)


def set_char_spacing(run, val=30):
    rPr = run._r.get_or_add_rPr()
    sp = OxmlElement('w:spacing')
    sp.set(qn('w:val'), str(val))
    rPr.append(sp)


def set_table_borders(table, color=None, sz=4):
    color = color or BORDER
    tbl = table._tbl
    tblPr = tbl.tblPr
    for old in tblPr.findall(qn('w:tblBorders')):
        tblPr.remove(old)
    borders = OxmlElement('w:tblBorders')
    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement('w:' + side)
        el.set(qn('w:val'), 'single'); el.set(qn('w:sz'), str(sz))
        el.set(qn('w:space'), '0'); el.set(qn('w:color'), color)
        borders.append(el)
    tblPr.append(borders)


def add_footer(doc, fp):
    sec = doc.sections[0]
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Сценарный отчёт · сборка 22.11.2026 + патчи 3.0–3.26 + ' + BUILD_LABEL + ' · отпечаток ' + fp + ' · стр. ')
    r.font.name = 'Arial'; r.font.size = Pt(9.5); r.font.color.rgb = RGBColor.from_string(MUTED)
    fld = OxmlElement('w:fldSimple'); fld.set(qn('w:instr'), 'PAGE')
    p._p.append(fld)


def new_doc(fp, subtitle):
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = Cm(1.8); sec.right_margin = Cm(1.8)
    sec.top_margin = Cm(1.6); sec.bottom_margin = Cm(1.6)
    st = doc.styles['Normal']
    st.font.name = 'Arial'; st.font.size = Pt(10.5)
    st.font.color.rgb = RGBColor.from_string(TEXT)
    for name, size, color in (('Heading 1', 17, ACCENT), ('Heading 2', 13.5, ACCENT), ('Heading 3', 11.5, TEXT)):
        s = doc.styles[name]
        s.font.name = 'Arial'; s.font.size = Pt(size)
        s.font.color.rgb = RGBColor.from_string(color)
    add_footer(doc, fp)
    return doc


def add_para(doc, text, bold=False, size=10.5, color=None):
    color = color or TEXT
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.name = 'Arial'; r.font.size = Pt(size); r.font.bold = bold
    r.font.color.rgb = RGBColor.from_string(color)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.12
    return p


def add_table(doc, rows):
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncols)
    set_table_borders(t)
    for i, row in enumerate(rows):
        for j in range(ncols):
            cell = t.cell(i, j)
            val = str(row[j]) if j < len(row) else ''
            cell.text = ''
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Arial'; r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor.from_string(HEADER_TEXT) if i == 0 else RGBColor.from_string(TEXT)
            r.font.bold = (i == 0)
            if i == 0:
                set_cell_shading(cell, HEADER)
            else:
                set_cell_shading(cell, BG)
    doc.add_paragraph()


def add_toc(doc, entries, pages, title='Содержание'):
    h = doc.add_paragraph()
    r = h.add_run(title)
    r.font.name = 'Arial'; r.font.size = Pt(17); r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(ACCENT)
    for k, (t, lvl) in enumerate(entries):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Cm(0 if lvl == 1 else 0.6)
        pf.space_after = Pt(1); pf.line_spacing = 1.0
        pf.tab_stops.add_tab_stop(Cm(17.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        pg = pages[k] if k < len(pages) else 1
        r = p.add_run(t)
        r.font.name = 'Arial'; r.font.size = Pt(10.5 if lvl == 1 else 10); r.font.bold = (lvl == 1)
        r.font.color.rgb = RGBColor.from_string(ACCENT)
        r2 = p.add_run('\t' + str(pg))
        r2.font.name = 'Arial'; r2.font.size = Pt(10); r2.font.color.rgb = RGBColor.from_string(ACCENT)
    doc.add_page_break()


def add_blocks(doc, blocks):
    entries = []
    for b in blocks:
        k = b['kind']
        if k == 'h1':
            doc.add_heading(b['text'], level=1)
            entries.append((b['text'], 1))
        elif k == 'h2':
            doc.add_heading(b['text'], level=2)
            entries.append((b['text'], 2))
        elif k == 'h3':
            doc.add_heading(b['text'], level=3)
        elif k == 'p':
            add_para(doc, b['text'])
        elif k == 'table':
            add_table(doc, b['rows'])
            if b.get('caption'):
                cp = add_para(doc, b['caption'], size=9.5, color=MUTED)
                for r in cp.runs:
                    r.italic = True
    return entries


# ---------------------------------------------------------------- Think Tank: «Документ решения»

def _tt_styles(doc):
    for name, size, color, bold in (('Normal', 11, TT['text'], False),
                                    ('Heading 1', 21, TT['text'], True),
                                    ('Heading 2', 15, TT['primary_dark'], True),
                                    ('Heading 3', 12, TT['primary_dark'], True)):
        s = doc.styles[name]
        s.font.name = 'Arial'; s.font.size = Pt(size); s.font.bold = bold
        s.font.color.rgb = RGBColor.from_string(color)


def add_table_tt(doc, rows):
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncols)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t, TT['rule'], sz=4)
    for i, row in enumerate(rows):
        for j in range(ncols):
            cell = t.cell(i, j)
            val = str(row[j]) if j < len(row) else ''
            cell.text = ''
            set_cell_margins(cell)
            set_cell_borders(cell, TT['rule'], sz=4)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run(val)
            r.font.name = 'Arial'; r.font.size = Pt(9.5)
            if i == 0:
                r.font.bold = True
                r.font.color.rgb = RGBColor.from_string(TT['primary_ink'])
                set_cell_shading(cell, TT['primary'])
            else:
                r.font.color.rgb = RGBColor.from_string(TT['text'])
                if j == 0:
                    r.font.bold = True
                set_cell_shading(cell, TT['alt'] if i % 2 == 0 else TT['bg'])
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(2)


def add_toc_tt(doc, entries, pages, title='Содержание'):
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(10)
    h.paragraph_format.space_after = Pt(4)
    r = h.add_run(title.upper())
    r.font.name = 'Arial'; r.font.size = Pt(10); r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(TT['primary_dark'])
    set_char_spacing(r, 40)
    set_para_border(h, 'bottom', TT['primary'], 12, 2)
    for k, (t, lvl) in enumerate(entries):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Cm(0 if lvl == 1 else 0.6)
        pf.space_after = Pt(1); pf.line_spacing = 1.05
        pf.tab_stops.add_tab_stop(Cm(17.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        pg = pages[k] if k < len(pages) else 1
        r = p.add_run(t)
        r.font.name = 'Arial'; r.font.size = Pt(10.5 if lvl == 1 else 10); r.font.bold = (lvl == 1)
        r.font.color.rgb = RGBColor.from_string(TT['primary_dark'] if lvl == 1 else TT['text'])
        r2 = p.add_run('\t' + str(pg))
        r2.font.name = 'Arial'; r2.font.size = Pt(10)
        r2.font.color.rgb = RGBColor.from_string(TT['primary_dark'])
    doc.add_page_break()


def build_decision_thinktank(fp, dec, pages, out_path):
    """«Документ решения» в стиле Think Tank: белый фон, тёмный текст, основной цвет #4bc8dc."""
    set_theme('light')
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = Cm(2.0); sec.right_margin = Cm(2.0)
    sec.top_margin = Cm(1.8); sec.bottom_margin = Cm(1.8)
    _tt_styles(doc)
    add_footer(doc, fp)
    bg = OxmlElement('w:background'); bg.set(qn('w:color'), TT['bg'])
    doc.element.insert(0, bg)

    kick = doc.add_paragraph()
    kick.paragraph_format.space_after = Pt(2)
    kr = kick.add_run('THINK TANK  ·  ДОКУМЕНТ РЕШЕНИЯ')
    kr.font.name = 'Arial'; kr.font.size = Pt(9.5); kr.font.bold = True
    kr.font.color.rgb = RGBColor.from_string(TT['primary_dark'])
    set_char_spacing(kr, 40)

    h1 = dec['blocks'][0]
    hp = doc.add_paragraph()
    hp.paragraph_format.space_after = Pt(6)
    hr = hp.add_run(h1['text'])
    hr.font.name = 'Arial'; hr.font.size = Pt(21); hr.font.bold = True
    hr.font.color.rgb = RGBColor.from_string(TT['text'])
    rule = doc.add_paragraph()
    rule.paragraph_format.space_after = Pt(8)
    set_para_border(rule, 'bottom', TT['primary'], 18, 1)

    intro = dec['blocks'][1]
    ip = doc.add_paragraph()
    ip.paragraph_format.space_after = Pt(10)
    ip.paragraph_format.left_indent = Cm(0.2)
    set_para_shading(ip, TT['tint'])
    set_para_border(ip, 'left', TT['primary'], 24, 6)
    ir = ip.add_run(intro['text'])
    ir.font.name = 'Arial'; ir.font.size = Pt(10.5)
    ir.font.color.rgb = RGBColor.from_string(TT['text'])

    ents = [(b['text'], 2) for b in dec['blocks'] if b['kind'] == 'h2']
    add_toc_tt(doc, ents, pages)

    for b in dec['blocks'][2:]:
        k = b['kind']
        if k == 'h1':
            continue
        if k == 'h2':
            h = doc.add_heading(b['text'], level=2)
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(4)
            set_para_border(h, 'bottom', TT['rule'], 6, 2)
        elif k == 'h3':
            doc.add_heading(b['text'], level=3)
        elif k == 'p':
            txt = b['text']
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.18
            if txt.startswith(('СТОЛБЕЦ', 'Итоговый вердикт', 'Кворум ядра', 'Триггеры')):
                p.paragraph_format.left_indent = Cm(0.2)
                set_para_shading(p, TT['tint'])
                set_para_border(p, 'left', TT['primary'], 18, 6)
            r = p.add_run(txt)
            r.font.name = 'Arial'; r.font.size = Pt(10.5)
            r.font.color.rgb = RGBColor.from_string(TT['text'])
        elif k == 'table':
            add_table_tt(doc, b['rows'])
            if b.get('caption'):
                cp = doc.add_paragraph()
                cp.paragraph_format.space_after = Pt(8)
                cr = cp.add_run(b['caption'])
                cr.font.name = 'Arial'; cr.font.size = Pt(9.5); cr.italic = True
                cr.font.color.rgb = RGBColor.from_string(TT['muted'])

    end = doc.add_paragraph()
    end.paragraph_format.space_before = Pt(14)
    set_para_border(end, 'top', TT['primary'], 12, 4)
    er = end.add_run('Конец «Документа решения» · стиль Think Tank · основной цвет #4bc8dc')
    er.font.name = 'Arial'; er.font.size = Pt(9.5); er.font.color.rgb = RGBColor.from_string(TT['muted'])

    doc.save(out_path)


def patch_dark(docx_path):
    tmp = docx_path + '.tmp'
    with zipfile.ZipFile(docx_path, 'r') as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for name in zin.namelist():
            data = zin.read(name)
            if name == 'word/document.xml':
                root = etree.fromstring(data)
                body = root.find('{%s}body' % W_NS)
                for b in root.findall('{%s}background' % W_NS):
                    root.remove(b)
                bg = etree.Element('{%s}background' % W_NS); bg.set('{%s}color' % W_NS, BG)
                root.insert(0, bg)
                for tc in root.iter('{%s}tc' % W_NS):
                    tcPr = tc.find('{%s}tcPr' % W_NS)
                    if tcPr is None:
                        tcPr = etree.Element('{%s}tcPr' % W_NS); tc.insert(0, tcPr)
                    if tcPr.find('{%s}shd' % W_NS) is None:
                        shd = etree.SubElement(tcPr, '{%s}shd' % W_NS)
                        shd.set('{%s}val' % W_NS, 'clear'); shd.set('{%s}color' % W_NS, 'auto'); shd.set('{%s}fill' % W_NS, BG)
                data = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            elif name == 'word/settings.xml':
                root = etree.fromstring(data)
                if root.find('{%s}displayBackgroundShape' % W_NS) is None:
                    root.insert(0, etree.Element('{%s}displayBackgroundShape' % W_NS))
                data = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            zout.writestr(name, data)
    os.replace(tmp, docx_path)


def main(pages_dec=None, pages_tech=None, theme='dark'):
    global BUILD_LABEL
    set_theme(theme)
    build = json.load(open(os.path.join(HERE, 'out', 'build.json'), encoding='utf-8'))
    _r = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    BUILD_LABEL = _r['versions']['patch']
    fp = build['fingerprint_4_0']
    dec = json.load(open(os.path.join(HERE, 'out', 'decision.json'), encoding='utf-8'))
    apx = json.load(open(os.path.join(HERE, 'out', 'appendix_g.json'), encoding='utf-8'))
    gates = json.load(open(os.path.join(HERE, 'out', 'gates.json'), encoding='utf-8'))
    fund = json.load(open(os.path.join(HERE, 'out', 'fund7.json'), encoding='utf-8'))
    risk = json.load(open(os.path.join(HERE, 'out', 'risk2.json'), encoding='utf-8'))
    rel = json.load(open(os.path.join(HERE, 'out', 'release.json'), encoding='utf-8'))
    review = json.load(open(os.path.join(HERE, 'out', 'review.json'), encoding='utf-8'))
    pd = json.load(open(pages_dec, encoding='utf-8')) if pages_dec and os.path.exists(pages_dec) else []
    pt = json.load(open(pages_tech, encoding='utf-8')) if pages_tech and os.path.exists(pages_tech) else []

    # «Документ решения» — ОДИН файл в стиле Think Tank (без тематических суффиксов); строим один раз (dark-прогон)
    p1 = os.path.join(OUT, 'Документ_решения_v12_4.0пр-ред10_Think_Tank.docx')
    if theme != 'light':
        build_decision_thinktank(fp, dec, pd, p1)

    # tech appendix — dark/print по теме (тема восстанавливается после Think Tank)
    set_theme(theme)
    t = new_doc(fp, 'Техприложение')
    t.add_heading('Техприложение. Сборка ' + BUILD_LABEL + ': Приложения Г–И', level=1)
    all_blocks = []
    for part in (apx['blocks'], gates['blocks'], fund['blocks'], risk['blocks'], rel['blocks'], review['blocks']):
        all_blocks.extend(part)
    ents_t = [(b['text'], 1 if b['kind'] == 'h1' else 2) for b in all_blocks if b['kind'] in ('h1', 'h2')]
    add_toc(t, ents_t, pt)
    add_blocks(t, all_blocks)
    suffix = '_print' if theme == 'light' else ''
    p2 = os.path.join(OUT, 'Техприложение_v12_4.0пр-ред10' + suffix + '.docx')
    t.save(p2); patch_dark(p2)

    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    vint = []
    for x in reg['release']['vintages']:
        fpv = fp if x['build'] == reg['versions']['patch'] else x['fingerprint']
        vint.append({'build': x['build'], 'fingerprint': fpv})
    with io.open(os.path.join(HERE, 'out', 'vintages.json'), 'w', encoding='utf-8', newline=chr(10)) as f:
        json.dump({'build': reg['versions']['patch'], 'date': reg['versions']['date'], 'vintages': vint,
                   'note': 'архив винтажей; история не в теле основного документа'}, f, ensure_ascii=False, indent=1)
    print('products saved', p1 if theme != 'light' else '(decision: Think Tank only)', p2, 'vintages', len(vint))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None, sys.argv[2] if len(sys.argv) > 2 else None, sys.argv[3] if len(sys.argv) > 3 else 'dark')
