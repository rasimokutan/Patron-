# -*- coding: utf-8 -*-
"""#07 - PATRON Excel ciktisini elektronik-tablo gorunumlu PNG'ye render et."""
import openpyxl
from PIL import Image, ImageDraw, ImageFont

XLSX = r'custom_addons/patron/project_docs/scenarios/export07.xlsx'
OUT  = r'custom_addons/patron/project_docs/scenarios/screenshots/07_patron_excel_dosya.png'

def font(path, sz):
    return ImageFont.truetype(path, sz)
CAL  = 'C:/Windows/Fonts/calibri.ttf'
CALB = 'C:/Windows/Fonts/calibrib.ttf'
CALI = 'C:/Windows/Fonts/calibrii.ttf'
f   = font(CAL, 26); fb = font(CALB, 26); fi = font(CALI, 24); fsm = font(CAL, 22)

wb = openpyxl.load_workbook(XLSX); ws = wb.active
rows = [[ (c if c is not None else '') for c in r] for r in ws.iter_rows(values_only=True)]
ncol = max(len(r) for r in rows)
for r in rows:
    while len(r) < ncol: r.append('')

def tr_num(v):
    if isinstance(v, float):
        s = '{:,.2f}'.format(v).replace(',', '#').replace('.', ',').replace('#', '.')
        return s
    if isinstance(v, int):
        return '{:,}'.format(v).replace(',', '.')
    return str(v)

# renkler (Excel/Calc benzeri)
GRID=(208,210,214); HDRBG=(242,243,245); HDRTX=(90,95,100); CELLTX=(33,33,33)
COLBG=(243,246,250); TITLEBG=(33,115,70); WHITE=(255,255,255); SEL=(33,115,70)
ZEBRA=(250,251,252)

# sutun genislikleri
rownum_w = 58
colw = [430, 230, 210] + [180]*(ncol-3)
colw = colw[:ncol]
rh = 40
barh = 46
top = barh + rh  # baslik bar + sutun harf satiri
W = rownum_w + sum(colw)
H = top + rh*len(rows) + 2

im = Image.new('RGB', (W, H), WHITE); d = ImageDraw.Draw(im)

# uygulama baslik cubugu
d.rectangle([0,0,W,barh], fill=TITLEBG)
d.text((16, barh//2-15), 'En_Cok_Satis_Yapan_5_Musteri.xlsx  —  PATRON! Excel raporu',
       font=fb, fill=WHITE)

# sutun harf satiri (A B C)
y0 = barh
d.rectangle([0,y0,W,y0+rh], fill=HDRBG)
d.rectangle([0,y0,rownum_w,y0+rh], fill=HDRBG)
x = rownum_w
letters = ['A','B','C','D','E','F'][:ncol]
for ci,cw in enumerate(colw):
    d.text((x+cw//2 - d.textlength(letters[ci],font=fsm)//2, y0+8), letters[ci], font=fsm, fill=HDRTX)
    x += cw

# satirlar
for ri, row in enumerate(rows):
    y = top + ri*rh
    # satir numarasi hucresi
    d.rectangle([0,y,rownum_w,y+rh], fill=HDRBG)
    d.text((rownum_w//2 - d.textlength(str(ri+1),font=fsm)//2, y+9), str(ri+1), font=fsm, fill=HDRTX)
    is_title = (ri==0)
    is_meta  = (ri in (1,2))
    is_header= any(str(c).strip() in ('musteri','toplam_ciro','siparis_sayisi') for c in row)
    is_sum   = (str(row[0]).strip() in ('Özet','toplam_ciro') and ri>=12)
    x = rownum_w
    for ci, cw in enumerate(colw):
        val = row[ci] if ci < len(row) else ''
        # hucre zemini
        bg = WHITE
        if is_header: bg = (232,238,247)
        elif ri>=5 and ri<=9 and ri%2==1: bg = ZEBRA
        d.rectangle([x,y,x+cw,y+rh], fill=bg)
        # metin
        if val != '':
            num = isinstance(val,(int,float))
            txt = tr_num(val)
            use = fb if (is_title or is_header or is_sum) else (fi if is_meta else f)
            col = (33,115,70) if is_title else (HDRTX if is_meta else CELLTX)
            tw = d.textlength(txt, font=use)
            tx = (x+cw-12-tw) if num else (x+12)
            d.text((tx, y+7), txt, font=use, fill=col)
        x += cw
    # grid yatay
    d.line([0,y,W,y], fill=GRID)

# grid dikey
x = rownum_w
d.line([rownum_w,barh,rownum_w,H], fill=GRID)
for cw in colw:
    x += cw; d.line([x,barh,x,H], fill=GRID)
d.line([0,top+len(rows)*rh,W,top+len(rows)*rh], fill=GRID)

im.save(OUT); print('saved', OUT, im.size)
