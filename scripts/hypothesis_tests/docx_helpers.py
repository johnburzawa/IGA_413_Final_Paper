"""Shared Word (OOXML) helpers for the write-up scripts."""
import re, zipfile, struct
from xml.sax.saxutils import escape as x
FONT = "Times New Roman"
hs = lambda p: str(int(round(p * 2)))
TP, BP, NS = 8.5, 11, 8

# ------------------------------------------------------------------ OOXML helpers
def run(t, i=False, b=False, sc=False, size=TP):
    rp = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/>' + ("<w:b/>" if b else "") + ("<w:i/>" if i else "") + ("<w:smallCaps/>" if sc else "")
    rp += f'<w:sz w:val="{hs(size)}"/><w:szCs w:val="{hs(size)}"/>'
    return f'<w:r><w:rPr>{rp}</w:rPr><w:t xml:space="preserve">{x(t)}</w:t></w:r>'
def md(s, size=TP):
    out = []
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", s):
        if not part: continue
        if part.startswith("**"): out.append(run(part[2:-2], b=True, size=size))
        elif part.startswith("*"): out.append(run(part[1:-1], i=True, size=size))
        else: out.append(run(part, size=size))
    return "".join(out)
def para(runs, size=TP, after=0, before=0, keep=False, line=None, jc=None):
    pp = "<w:keepNext/>" if keep else ""
    ln = line or int(size * 1.15 * 20)
    pp += f'<w:spacing w:before="{before}" w:after="{after}" w:line="{ln}" w:lineRule="{"exact" if not line else "auto"}"/>'
    if jc: pp += f'<w:jc w:val="{jc}"/>'
    pp += f'<w:rPr><w:sz w:val="{hs(size)}"/><w:szCs w:val="{hs(size)}"/></w:rPr>'
    return f"<w:p><w:pPr>{pp}</w:pPr>{runs}</w:p>"
def cell(w, content, span=1, bottom=None, vmerge=None, pad=0):
    tc = f'<w:tcW w:w="{w}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{span}"/>' if span > 1 else '')
    if vmerge == "restart": tc += '<w:vMerge w:val="restart"/>'
    elif vmerge == "cont": tc += '<w:vMerge/>'
    if bottom: tc += f'<w:tcBorders><w:bottom w:val="single" w:sz="{bottom}" w:space="0" w:color="000000"/></w:tcBorders>'
    if pad: tc += f'<w:tcMar><w:top w:w="{pad}" w:type="dxa"/></w:tcMar>'
    return f"<w:tc><w:tcPr>{tc}</w:tcPr>{content}</w:tc>"
def row(cells, header=False):
    return f"<w:tr><w:trPr><w:cantSplit/>{'<w:tblHeader/>' if header else ''}</w:trPr>{''.join(cells)}</w:tr>"
def mktable(grid, rws):
    tb = ('<w:tblBorders><w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/><w:left w:val="nil"/>'
          '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/><w:right w:val="nil"/>'
          '<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders>')
    g = "".join(f'<w:gridCol w:w="{w}"/>' for w in grid)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(grid)}" w:type="dxa"/>{tb}<w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="15" w:type="dxa"/><w:left w:w="60" w:type="dxa"/><w:bottom w:w="15" w:type="dxa"/>'
            '<w:right w:w="60" w:type="dxa"/></w:tblCellMar><w:tblLook w:val="0000"/></w:tblPr>'
            f'<w:tblGrid>{g}</w:tblGrid>{"".join(rws)}</w:tbl>')
def caption(label, text, size=10):
    return para(run(label + " ", b=True, sc=True, size=size) + run(text, size=size), size=size, after=80, keep=True)

def png_size(p):
    with open(p, "rb") as f: h = f.read(24)
    return struct.unpack(">II", h[16:24])
IMGS = []
def figure(fname, num, cap, width_in=6.0):
    w, h = png_size(FIG + fname); cx = int(width_in * 914400); cy = int(cx * h / w)
    rid = f"rIdImg{len(IMGS)+1}"; IMGS.append((rid, fname)); n = len(IMGS)
    drawing = (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
               f'<wp:docPr id="{n}" name="Figure {n}"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
               f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="{fname}"/><pic:cNvPicPr/></pic:nvPicPr>'
               f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
               f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
               f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
    return caption(f"Figure {num}.", cap) + f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="0" w:after="60"/><w:jc w:val="center"/></w:pPr>{drawing}</w:p>'
def body(s): return para(md(s, size=BP), size=BP, line=276, after=160)
def head(s): return para(run(s, b=True, size=BP + 1), size=BP + 1, line=276, before=240, after=120, keep=True)
def fnote(s): return para(md(s, size=NS), size=NS, after=200)

def write_docx(OUT, FIG, body_xml):
    pg = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    sect = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
            '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
    NSD = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
           'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
           'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
           'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
    doc = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NSD}><w:body>' + body_xml + sect + "</w:body></w:document>"
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              f'<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              f'<w:sz w:val="{hs(BP)}"/><w:szCs w:val="{hs(BP)}"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault>'
              '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
             + "".join(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{f}"/>' for rid, f in IMGS)
             + '</Relationships>')
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct); z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc); z.writestr("word/styles.xml", styles)
        z.writestr("word/_rels/document.xml.rels", drels)
        for _, f in IMGS: z.write(FIG + f, "word/media/" + f)
