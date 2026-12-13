# -*- coding: utf-8 -*-
import sys, os, html, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data1, data2, data3, data4, data5

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle as PS
from reportlab.lib.enums import TA_JUSTIFY, TA_RIGHT, TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, Table, TableStyle, PageBreak, HRFlowable)

BASE = os.path.dirname(os.path.abspath(__file__))
KAI_SRC = '/var/minis/shared/fonts/FZSJ-YANZQKS.ttf'
WQY = '/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc'
OUT = os.path.join(BASE, 'FastTracker2_Manual_中文精译.pdf')

BLOCKS = data1.BLOCKS + data2.BLOCKS + data3.BLOCKS + data4.BLOCKS + data5.BLOCKS

# ---------- 补全中文避头标点（reportlab 自带表只含日文标点）----------
import reportlab.platypus.paragraph as _rp
from reportlab.lib import textsplit as _ts
_extra = '\uff0c\uff1b\uff1a\uff1f\uff01\u201d\u2019\u300b\u300f\uff65\uff0e'
if _extra[0] not in _ts.ALL_CANNOT_START:
    _ts.ALL_CANNOT_START = _ts.ALL_CANNOT_START + _extra
    _rp.ALL_CANNOT_START = _ts.ALL_CANNOT_START


# ---------- 字符子集化，避免 PDF 塞进 6.7MB 字体 ----------
def collect_chars():
    s = set()
    def walk(v):
        if isinstance(v, str):
            s.update(v)
        elif isinstance(v, (list, tuple)):
            for x in v: walk(x)
    walk(BLOCKS)
    s.update('第一章二三四十章五除节六CH.0123456789 —·　，。、：；！？（）《》「」“”…—–-+=×÷%$#&*')
    return ''.join(sorted(c for c in s if not c.isspace())) + ' '

def subset_font(src, chars, dst):
    from fontTools import subset as ftsubset
    opts = ftsubset.Options()
    opts.layout_features = ['*']
    opts.name_IDs = ['*']
    opts.notdef_outline = True
    opts.recalc_bounds = True
    font = ftsubset.load_font(src, opts)
    sub = ftsubset.Subsetter(options=opts)
    sub.populate(text=chars)
    sub.subset(font)
    ftsubset.save_font(font, dst, opts)
    return dst

KAI_SUB = os.path.join(BASE, '_kai_sub.ttf')
if not os.path.exists(KAI_SUB) or os.path.getmtime(KAI_SUB) < os.path.getmtime(KAI_SRC):
    subset_font(KAI_SRC, collect_chars(), KAI_SUB)

pdfmetrics.registerFont(TTFont('Kai', KAI_SUB))
pdfmetrics.registerFont(TTFont('NotoB', WQY, subfontIndex=0))
pdfmetrics.registerFont(TTFont('Mono', WQY, subfontIndex=1))
pdfmetrics.registerFontFamily('Kai', normal='Kai', bold='NotoB', italic='Kai', boldItalic='NotoB')

# ---------- 样式 ----------
def S(name, **kw):
    base = dict(fontName='Kai', fontSize=10.3, leading=17.0, wordWrap='CJK',
                textColor=colors.HexColor('#1c1c1c'), alignment=0)
    base.update(kw)
    return PS(name, **base)

ST = {
 'p':    S('p', spaceAfter=4.5, firstLineIndent=20),
 'q':    S('q', fontSize=9.4, leading=15, textColor=colors.HexColor('#8b8371'), spaceAfter=7, firstLineIndent=0),
 'h2':   S('h2', fontSize=17.5, leading=23, textColor=colors.HexColor('#111111'), spaceBefore=6, spaceAfter=9, keepWithNext=1, alignment=0),
 'h3':   S('h3', fontSize=12.6, leading=18, textColor=colors.HexColor('#111111'), spaceBefore=11, spaceAfter=4, keepWithNext=1, alignment=0),
 'h4':   S('h4', fontSize=10.9, leading=16, textColor=colors.HexColor('#333333'), spaceBefore=7, spaceAfter=2, keepWithNext=1, alignment=0),
 'ex':   S('ex', fontName='Mono', fontSize=8.3, leading=13.2, textColor=colors.HexColor('#262626'), alignment=0, spaceAfter=0, firstLineIndent=0),
 'tip':  S('tip', fontSize=9.3, leading=15, textColor=colors.HexColor('#5d5d5d'), spaceAfter=5, firstLineIndent=0),
 'note': S('note', fontSize=9.4, leading=15.4, textColor=colors.HexColor('#333333'), alignment=0, firstLineIndent=0),
 'sign': S('sign', fontSize=9.6, leading=15, textColor=colors.HexColor('#4d4d4d'), alignment=TA_RIGHT, spaceAfter=6),
 'ul':   S('ul', fontSize=10.2, leading=16.2, leftIndent=14, bulletIndent=2, spaceAfter=2, firstLineIndent=0),
 'qa':   S('qa', fontSize=10.2, leading=16.4, leftIndent=14, firstLineIndent=0, spaceAfter=1),
 'qaq':  S('qaq', fontSize=10.2, leading=16.4, firstLineIndent=0, spaceAfter=1, textColor=colors.HexColor('#8a1d22')),
 'end':  S('end', fontSize=10, leading=16, alignment=TA_CENTER, textColor=colors.HexColor('#777777'), spaceBefore=16),
 'td':   S('td', fontSize=9.2, leading=13.6, alignment=0, firstLineIndent=0, spaceAfter=0),
 'th':   S('th', fontSize=9.0, leading=13.4, alignment=0, firstLineIndent=0, textColor=colors.HexColor('#222222'), fontName='NotoB'),
 'cover_t': S('ct', fontSize=27, leading=36, alignment=0, textColor=colors.HexColor('#111111')),
 'cover_s': S('cs', fontName='Mono', fontSize=10.2, leading=16, textColor=colors.HexColor('#4a4a4a'), alignment=0),
 'cover_m': S('cm', fontSize=9.2, leading=15, textColor=colors.HexColor('#4a4a4a'), alignment=TA_JUSTIFY, firstLineIndent=0),
 'meta': S('meta', fontSize=8.6, leading=13.6, textColor=colors.HexColor('#555555')),
}

from fontTools.ttLib import TTFont as FTFont
_CMAP = set(FTFont(KAI_SUB).getBestCmap().keys())

def _fallback(seg):
    res, invert = [], False
    for ch in seg:
        bad = (ord(ch) not in _CMAP) and (not ch.isspace())
        if bad and not invert:
            res.append('<font name="NotoB">'); invert = True
        elif not bad and invert:
            res.append('</font>'); invert = False
        res.append(ch)
    if invert:
        res.append('</font>')
    return ''.join(res)

_ASCII = re.compile(r'[\x20-\x7E]+')

def fix(text):
    parts = re.split(r'(<[^>]+>)', text)
    out = []
    for p in parts:
        if p.startswith('<'):
            out.append(p); continue
        # 西文/数字段用比例宽度字体（楷体字库的 ASCII 是全角等宽，直接排会松）
        seg = _ASCII.sub(lambda m: '<font name="NotoB">%s</font>' % m.group(0), _fallback(p))
        out.append(seg)
    return ''.join(out)

def P(text, st='p'):
    return Paragraph(fix(text), ST[st])

def hr(w=1, color='#111111', before=2, after=8):
    return HRFlowable(width='100%', thickness=w, color=colors.HexColor(color),
                      spaceBefore=before, spaceAfter=after)

def exbox(text):
    t = Table([[P(text, 'ex')]], colWidths=[166*mm])
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#f7f4ea')),
        ('BOX',(0,0),(-1,-1),0.4,colors.HexColor('#dcd5c4')),
        ('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),6),
        ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),
    ]))
    return [Spacer(1,2), t, Spacer(1,7)]

def notebox(text):
    t = Table([[P(text, 'note')]], colWidths=[166*mm])
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#f4f1e6')),
        ('LINEBEFORE',(0,0),(0,-1),2,colors.HexColor('#8a1d22')),
        ('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),7),
        ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
    ]))
    return [Spacer(1,3), t, Spacer(1,8)]

def mk_table(rows, widths=None):
    head = [P(c, 'th') for c in rows[0]]
    body = [[P(c, 'td') for c in r] for r in rows[1:]]
    data = [head] + body
    if widths is None:
        widths = [30*mm, 52*mm, 84*mm]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeade')),
        ('LINEBELOW',(0,0),(-1,0),1.1,colors.HexColor('#222222')),
        ('LINEBELOW',(0,1),(-1,-2),0.35,colors.HexColor('#d8d2c2')),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),
        ('TOPPADDING',(0,0),(-1,-1),3.4),('BOTTOMPADDING',(0,0),(-1,-1),3.4),
    ]))
    return [Spacer(1,2), t, Spacer(1,8)]

def mk_table2(rows, widths=None):
    data = [[P(a,'td'), P(b,'td')] for a,b in rows]
    t = Table(data, colWidths=widths or [60*mm, 60*mm])
    t.setStyle(TableStyle([
        ('BOX',(0,0),(-1,-1),0.4,colors.HexColor('#d8d2c2')),
        ('INNERGRID',(0,0),(-1,-1),0.3,colors.HexColor('#e4dfd2')),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
        ('TOPPADDING',(0,0),(-1,-1),2.6),('BOTTOMPADDING',(0,0),(-1,-1),2.6),
    ]))
    return [Spacer(1,2), t, Spacer(1,8)]

# ---------- 页眉页脚 ----------
def on_page(canv, doc):
    canv.saveState()
    W, H = A4
    if doc.page > 1:
        canv.setFont('Mono', 7.2)
        canv.setFillColor(colors.HexColor('#7a7365'))
        canv.drawString(62, H-40, 'FastTracker 2 · Manual')
        canv.drawRightString(W-62, H-40, '中文精译版')
        canv.setStrokeColor(colors.HexColor('#c9c2b0'))
        canv.setLineWidth(0.5)
        canv.line(62, H-46, W-62, H-46)
        canv.setFont('Kai', 8)
        canv.setFillColor(colors.HexColor('#6d6558'))
        canv.drawCentredString(W/2, 30, '— %d —' % (doc.page-1))
    canv.restoreState()

# ---------- 组装 ----------
story = []
for b in BLOCKS:
    k = b[0]
    if k == 'cover_title':
        story += [Spacer(1,150), P(b[1], 'cover_t'), Spacer(1,8)]
    elif k == 'cover_sub':
        story += [P(b[1], 'cover_s'), Spacer(1,14), hr(1.2,'#111111',0,10)]
    elif k == 'cover_meta':
        story += [P(b[1], 'cover_m'), Spacer(1,30), hr(0.6,'#c9c2b0',0,8), PageBreak()]
    elif k == 'h2':
        no = b[2] if len(b) > 2 else ''
        label = '<font name="Mono" size="8.6" color="#8a1d22">%s</font>&nbsp;&nbsp;&nbsp;%s' % (no, b[1]) if no else b[1]
        story += [Spacer(1,10), hr(1.0,'#111111',0,7), P(label, 'h2')]
    elif k == 'h3':
        if len(b) > 2:
            story.append(P('<font name="Mono" size="8.4" color="#8a1d22">%s</font>&nbsp;&nbsp;%s' % (b[1], b[2]), 'h3'))
        else:
            story.append(P(b[1], 'h3'))
    elif k == 'h4':
        story.append(P(b[1], 'h4'))
    elif k == 'p':
        story.append(P(b[1]))
    elif k == 'q':
        story.append(P(b[1], 'q'))
    elif k == 'tip':
        story.append(P(b[1], 'tip'))
    elif k == 'sign':
        story.append(P(b[1], 'sign'))
    elif k == 'ex':
        story += exbox(b[1].replace('\n', '<br/>'))
    elif k == 'note':
        story += notebox(b[1])
    elif k == 'ul':
        for item in b[1]:
            story.append(P('・' + item, 'ul'))
        story.append(Spacer(1,4))
    elif k == 'tbl':
        story += mk_table(b[1])
    elif k == 'tbl2':
        story += mk_table2(b[1])
    elif k == 'qa':
        story.append(P('问：' + b[1], 'qaq'))
        story.append(P('答：' + b[2], 'qa'))
        story.append(Spacer(1,3))
    elif k == 'end':
        story.append(P(b[1], 'end'))

doc = BaseDocTemplate(OUT, pagesize=A4,
                      leftMargin=62, rightMargin=62, topMargin=60, bottomMargin=48,
                      title='FastTracker 2 官方手册（中文精译）', author='Triton / UWP — 中文精译')
frame = Frame(62, 48, A4[0]-124, A4[1]-108, id='main',
              leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
doc.addPageTemplates([PageTemplate(id='all', frames=[frame], onPage=on_page)])
doc.build(story)
print('OK', OUT, os.path.getsize(OUT))
