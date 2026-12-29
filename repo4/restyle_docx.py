# -*- coding: utf-8 -*-
"""restyle_docx.py — тёмная тема, шрифт, кегль, таблицы, фон, TOC для основного документа."""
import io
import json
import os
import re
import sys
import zipfile
from lxml import etree

W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
W = '{%s}' % W_NS
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'

BG = '0B0D10'; SURF = '14181F'; TEXT = 'E8ECF2'; MUTED = '9AA6B5'; ACCENT = '4DA3FF'; HEADER = '123A5A'; BORDER = '2A3442'
THEME = 'dark'


def set_theme(theme):
    global BG, SURF, TEXT, MUTED, ACCENT, HEADER, BORDER, THEME
    THEME = theme
    if theme == 'light':
        BG = 'FFFFFF'; SURF = 'F5F7FA'; TEXT = '1A1A1A'; MUTED = '5A6472'
        ACCENT = '1F5FBF'; HEADER = 'DCE6F1'; BORDER = 'C9D2DC'
    else:
        BG = '0B0D10'; SURF = '14181F'; TEXT = 'E8ECF2'; MUTED = '9AA6B5'
        ACCENT = '4DA3FF'; HEADER = '123A5A'; BORDER = '2A3442'

def color_map():
    if THEME == 'light':
        return {'1A1A1A': '1A1A1A', '3A3A33': '1A1A1A', '46413A': '1A1A1A', '1C1B18': '1A1A1A', '000000': '1A1A1A',
                '8A8A8F': '5A6472', '6E6B65': '5A6472', '44444D': '5A6472', 'FFFFFF': 'FFFFFF'}
    return {'1A1A1A': TEXT, '3A3A33': TEXT, '46413A': TEXT, '1C1B18': TEXT, '000000': TEXT,
            '8A8A8F': MUTED, '6E6B65': MUTED, '44444D': MUTED, 'FFFFFF': 'FFFFFF'}


def fill_map():
    return {'46403a': HEADER, '46403A': HEADER, 'f1efeb': SURF, 'F1EFEB': SURF}


def ptext(p):
    out = []
    for el in p.iter():
        if el.tag == W + 't':
            out.append(el.text or '')
        elif el.tag == W + 'tab':
            out.append('\t')
        elif el.tag == W + 'br':
            out.append('\n')
    return ''.join(out)


def set_text(node, text):
    node.text = text
    if text.startswith(' ') or text.endswith(' '):
        node.set(XML_SPACE, 'preserve')


def restyle_xml(xml_bytes, toc_pages=None):
    root = etree.fromstring(xml_bytes)
    body = root.find(W + 'body')
    # page background
    for b in root.findall(W + 'background'):
        root.remove(b)
    bg = etree.Element(W + 'background')
    bg.set(W + 'color', BG)
    root.insert(0, bg)
    # remove per-page section breaks (content flows naturally)
    for ppr in list(root.iter(W + 'pPr')):
        for sp in list(ppr.findall(W + 'sectPr')):
            ppr.remove(sp)
    # remove embedded footer paragraphs (real footer will be a footer part)
    for p in list(body.findall(W + 'p')):
        if clean_title(ptext(p)).startswith('Сценарный отчёт · сборка'):
            body.remove(p)
    # final section: A4, normal margins, footer reference
    sect = body.find(W + 'sectPr')
    if sect is not None:
        for tag in ('pgMar', 'pgSz'):
            old_el = sect.find(W + tag)
            if old_el is not None:
                sect.remove(old_el)
        pgsz = etree.Element(W + 'pgSz'); pgsz.set(W + 'w', '11906'); pgsz.set(W + 'h', '16838')
        pgmar = etree.Element(W + 'pgMar')
        for k, v in (('top', '1020'), ('right', '1020'), ('bottom', '1020'), ('left', '1020'),
                     ('header', '720'), ('footer', '720'), ('gutter', '0')):
            pgmar.set(W + k, v)
        sect.insert(0, pgmar); sect.insert(0, pgsz)
        fr = etree.Element(W + 'footerReference')
        fr.set(W + 'type', 'default'); fr.set('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id', 'rIdFooter1')
        sect.insert(0, fr)
    # fonts / sizes / colors / shading / borders / spacing
    for el in root.iter():
        if el.tag == W + 'rFonts':
            for a in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
                el.set(W + a, 'Arial')
        elif el.tag == W + 'sz':
            try:
                v = int(el.get(W + 'val'))
                if v < 19:
                    el.set(W + 'val', '19')
            except (TypeError, ValueError):
                pass
        elif el.tag == W + 'color':
            v = el.get(W + 'val')
            if v and v.upper() in color_map():
                nv = color_map()[v.upper()]
                if THEME == 'light' and v.upper() == 'FFFFFF':
                    nv = TEXT  # шапка таблицы на светлом фоне — тёмный текст (белое на белом снято)
                el.set(W + 'val', nv)
        elif el.tag == W + 'shd':
            f = el.get(W + 'fill')
            if f and f in fill_map():
                el.set(W + 'fill', fill_map()[f])
        elif el.tag in (W + 'start', W + 'top', W + 'end', W + 'bottom', W + 'left', W + 'right',
                        W + 'insideH', W + 'insideV', W + 'tl2br', W + 'tr2bl'):
            c = el.get(W + 'color')
            if c and c.upper() in ('D9D5CF', '#D9D5CF', 'D9D5CE'):
                el.set(W + 'color', '#' + BORDER)
        elif el.tag.endswith('}extent') or el.tag.endswith('}ext'):
            cx = el.get('cx'); cy = el.get('cy')
            if cx and cy and cx.isdigit() and cy.isdigit():
                f = 6264000.0 / float(cx)
                el.set('cx', '6264000'); el.set('cy', str(int(float(cy) * f)))
        elif el.tag == W + 'spacing':
            lr = el.get(W + 'lineRule')
            ln = el.get(W + 'line')
            if lr == 'exact' and ln and ln.isdigit() and int(ln) < 220:
                el.set(W + 'lineRule', 'auto')
                el.set(W + 'line', '240')
    # table cell background
    for tc in root.iter(W + 'tc'):
        tcPr = tc.find(W + 'tcPr')
        if tcPr is None:
            tcPr = etree.Element(W + 'tcPr')
            tc.insert(0, tcPr)
        if tcPr.find(W + 'shd') is None:
            shd = etree.SubElement(tcPr, W + 'shd')
            shd.set(W + 'val', 'clear'); shd.set(W + 'color', 'auto'); shd.set(W + 'fill', BG)
    # TOC rebuild
    if toc_pages is not None:
        rebuild_toc(body, toc_pages)
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)


def clean_title(s):
    return re.sub(r'\s+', ' ', s.replace('\n', ' ')).strip()


def collect_headings(body):
    paras = list(body.iter(W + 'p'))
    out = []
    for p in paras:
        s = clean_title(ptext(p))
        if not s or len(s) > 190:
            continue
        if s in ('Содержание',) or s.startswith('Действующие числа сборки'):
            continue
        if s.startswith('Открытое правительство'):
            continue
        if '....' in s:
            continue
        szs = [int(x.get(W + 'val')) for x in p.iter(W + 'sz') if x.get(W + 'val')]
        if not szs:
            continue
        mx = max(szs)
        if mx >= 40 or s.startswith('Приложение '):
            out.append((s, 1))
        elif mx == 29:
            out.append((s, 2))
    return out


def make_toc_para(title, page, level):
    p = etree.Element(W + 'p')
    ppr = etree.SubElement(p, W + 'pPr')
    sp = etree.SubElement(ppr, W + 'spacing')
    sp.set(W + 'line', '280'); sp.set(W + 'lineRule', 'auto')
    sp.set(W + 'before', '0'); sp.set(W + 'after', '0')
    ind = etree.SubElement(ppr, W + 'ind')
    ind.set(W + 'left', '0' if level == 1 else '240')
    ind.set(W + 'right', '0'); ind.set(W + 'firstLine', '0')
    tabs = etree.SubElement(ppr, W + 'tabs')
    tab = etree.SubElement(tabs, W + 'tab')
    tab.set(W + 'val', 'right'); tab.set(W + 'leader', 'dot'); tab.set(W + 'pos', '9600')
    r = etree.SubElement(p, W + 'r')
    rp = etree.SubElement(r, W + 'rPr')
    rf = etree.SubElement(rp, W + 'rFonts')
    for a in ('ascii', 'hAnsi', 'eastAsia'):
        rf.set(W + a, 'Arial')
    col = etree.SubElement(rp, W + 'color'); col.set(W + 'val', ACCENT)
    sz = etree.SubElement(rp, W + 'sz'); sz.set(W + 'val', '21' if level == 1 else '20')
    if level == 1:
        etree.SubElement(rp, W + 'b')
    t = etree.SubElement(r, W + 't')
    set_text(t, title)
    r2 = etree.SubElement(p, W + 'r')
    rp2 = etree.SubElement(r2, W + 'rPr')
    rf2 = etree.SubElement(rp2, W + 'rFonts')
    for a in ('ascii', 'hAnsi', 'eastAsia'):
        rf2.set(W + a, 'Arial')
    col2 = etree.SubElement(rp2, W + 'color'); col2.set(W + 'val', ACCENT)
    sz2 = etree.SubElement(rp2, W + 'sz'); sz2.set(W + 'val', '20')
    tabn = etree.SubElement(r2, W + 'tab')
    t2 = etree.SubElement(r2, W + 't'); set_text(t2, str(page))
    return p


def add_page_break_before(body, p):
    brp = etree.Element(W + 'p')
    r = etree.SubElement(brp, W + 'r')
    br = etree.SubElement(r, W + 'br'); br.set(W + 'type', 'page')
    idx = list(body).index(p)
    body.insert(idx, brp)


def rebuild_toc(body, pages):
    paras = list(body.iter(W + 'p'))
    p_cont = None
    for p in paras:
        if clean_title(ptext(p)) == 'Содержание':
            p_cont = p
            break
    assert p_cont is not None
    add_page_break_before(body, p_cont)
    # find body heading "1. Резюме для читателя" without dots
    p_body = None
    for p in paras:
        s = clean_title(ptext(p))
        if s == '1. Резюме для читателя' and '....' not in s:
            p_body = p
            break
    assert p_body is not None
    children = list(body)
    i0 = children.index(p_cont)
    i1 = children.index(p_body)
    # keep "Действующие числа" block (from its heading through rule paragraph)
    keep = []
    started = False
    for el in children[i0 + 1:i1]:
        s = clean_title(ptext(el)) if el.tag == W + 'p' else ''
        if el.tag == W + 'p' and s.startswith('Действующие числа сборки'):
            started = True
        if started:
            keep.append(el)
        if started and el.tag == W + 'p' and s.startswith('Правило реестра (3.4/1.80'):
            break
    # remove old TOC + kept block from body
    for el in children[i0 + 1:i1]:
        body.remove(el)
    # insert new TOC after p_cont
    idx = list(body).index(p_cont)
    heads = collect_headings(body)
    new_paras = []
    for k, (title, lvl) in enumerate(heads):
        pg = pages[k] if k < len(pages) else 1
        new_paras.append(make_toc_para(title, pg, lvl))
    # page break after TOC
    brp = etree.Element(W + 'p')
    r = etree.SubElement(brp, W + 'r')
    br = etree.SubElement(r, W + 'br'); br.set(W + 'type', 'page')
    for j, el in enumerate(new_paras + [brp] + keep):
        body.insert(idx + 1 + j, el)
    for p in list(body.iter(W + 'p')):
        s = clean_title(ptext(p))
        if s.startswith('Приложение ') and '. Сборка ' in s:
            if not (list(body).index(p) > 0 and ptext(list(body)[list(body).index(p) - 1]).strip() == ''):
                pass
            add_page_break_before(body, p)
    return heads


def restyle_styles(xml_bytes):
    root = etree.fromstring(xml_bytes)
    for el in root.iter():
        if el.tag == W + 'rFonts':
            for a in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
                el.set(W + a, 'Arial')
        elif el.tag == W + 'color':
            v = el.get(W + 'val')
            if v and v.upper() in color_map():
                el.set(W + 'val', color_map()[v.upper()])
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)


def restyle_settings(xml_bytes):
    root = etree.fromstring(xml_bytes)
    if root.find(W + 'displayBackgroundShape') is None:
        el = etree.Element(W + 'displayBackgroundShape')
        root.insert(0, el)
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)


def make_footer(fp, build='4.0-пр-ред.9'):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + chr(10) +
            '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
            '<w:r><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial"/>'
            '<w:color w:val="' + MUTED + '"/><w:sz w:val="19"/></w:rPr>'
            '<w:t>Сценарный отчёт · сборка 22.11.2026 + патчи 3.0–3.26 + ' + build + ' · штамп при выпуске · отпечаток ' + fp + ' · стр. </w:t></w:r>'
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            '<w:r><w:t>1</w:t></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>').encode('utf-8')


def patch_rels(data):
    root = etree.fromstring(data)
    ns = 'http://schemas.openxmlformats.org/package/2006/relationships'
    rns = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    for rel in root.findall('{%s}Relationship' % ns):
        if rel.get('Id') == 'rIdFooter1':
            root.remove(rel)
    rel = etree.SubElement(root, '{%s}Relationship' % ns)
    rel.set('Id', 'rIdFooter1')
    rel.set('Type', rns + '/footer')
    rel.set('Target', 'footer1.xml')
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)


def main(src_docx, xml_path, fig_dir, out_docx, toc_pages_json=None, theme='dark'):
    set_theme(theme)
    pages = None
    if toc_pages_json and os.path.exists(toc_pages_json):
        pages = json.load(open(toc_pages_json, encoding='utf-8'))
    fp = '4.0-f95a-03ef-39d8'
    build_label = '4.0-пр-ред.9'
    try:
        bj = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', 'build.json'), encoding='utf-8'))
        fp = bj.get('fingerprint_4_0', fp)
    except Exception:
        pass
    try:
        rg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'registry.yaml'), encoding='utf-8'))
        build_label = rg['versions']['patch']
    except Exception:
        pass
    xml = open(xml_path, 'rb').read()
    new_xml = restyle_xml(xml, pages)
    with zipfile.ZipFile(src_docx, 'r') as zin:
        names = zin.namelist()
        with zipfile.ZipFile(out_docx, 'w', zipfile.ZIP_DEFLATED) as zout:
            for name in names:
                data = zin.read(name)
                if name == 'word/document.xml':
                    data = new_xml
                elif name == 'word/styles.xml':
                    data = restyle_styles(data)
                elif name == 'word/settings.xml':
                    data = restyle_settings(data)
                elif name == 'word/_rels/document.xml.rels':
                    data = patch_rels(data)
                elif name.startswith('word/media/') and fig_dir:
                    fn = os.path.basename(name)
                    fpath = os.path.join(fig_dir, fn)
                    if os.path.exists(fpath):
                        data = open(fpath, 'rb').read()
                zi = zipfile.ZipInfo(name, date_time=(2026, 12, 26, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zout.writestr(zi, data)
            zi = zipfile.ZipInfo('word/footer1.xml', date_time=(2026, 12, 26, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, make_footer(fp, build_label))
    print('restyled', out_docx, 'pages_map', bool(pages))


if __name__ == '__main__':
    main(*sys.argv[1:])
