# -*- coding: utf-8 -*-
"""#21 - Sistem mimarisi diyagrami (3 katman: kullanici / uygulamalar / ortak altyapi)."""
from PIL import Image, ImageDraw, ImageFont

OUT = r'custom_addons/patron/project_docs/scenarios/screenshots/21_patron_mimari.png'
CAL='C:/Windows/Fonts/calibri.ttf'; CALB='C:/Windows/Fonts/calibrib.ttf'; CALI='C:/Windows/Fonts/calibrii.ttf'
def F(p,s): return ImageFont.truetype(p,s)
f_title=F(CALB,42); f_hdr=F(CALB,30); f_b=F(CAL,24); f_bb=F(CALB,25); f_lbl=F(CALI,21); f_inf=F(CALB,26); f_infs=F(CAL,22)

W,H = 1780, 1240
WHITE=(255,255,255); DARK=(28,28,28); GRAY=(90,95,100)
TEAL=(18,150,171); TEAL_F=(214,240,244)
GREEN=(30,140,74); GREEN_F=(215,245,227)
BLUE=(46,134,193); BLUE_F=(218,236,248)
AMBER=(196,134,4); AMBER_F=(252,236,207)
BORD=(190,196,203)

im=Image.new('RGB',(W,H),WHITE); d=ImageDraw.Draw(im)

def box(x,y,w,h,fill,line,rad=18,lw=3):
    d.rounded_rectangle([x,y,x+w,y+h], radius=rad, fill=fill, outline=line, width=lw)
def ctext(cx,y,t,fnt,col):
    d.text((cx-d.textlength(t,font=fnt)/2, y), t, font=fnt, fill=col)
def arrow(x1,y1,x2,y2,col,wd=5):
    d.line([x1,y1,x2,y2], fill=col, width=wd)
    import math
    ang=math.atan2(y2-y1,x2-x1); L=18; a=0.5
    d.polygon([(x2,y2),(x2-L*math.cos(ang-a),y2-L*math.sin(ang-a)),
               (x2-L*math.cos(ang+a),y2-L*math.sin(ang+a))], fill=col)

# baslik
ctext(W//2, 26, 'PATRON! ve RAG Yardım Asistanı — Sistem Mimarisi', f_title, DARK)

# yerel sinir (kesikli)
bx0,by0,bx1,by1 = 28, 96, W-28, H-78
for i in range(bx0,bx1,26): d.line([i,by0,i+14,by0], fill=(120,170,150), width=3)
for i in range(bx0,bx1,26): d.line([i,by1,i+14,by1], fill=(120,170,150), width=3)
for j in range(by0,by1,26): d.line([bx0,j,bx0,j+14], fill=(120,170,150), width=3)
for j in range(by0,by1,26): d.line([bx1,j,bx1,j+14], fill=(120,170,150), width=3)
d.rounded_rectangle([bx0+8,by0+8,bx0+560,by0+46], radius=10, fill=(232,245,238))
d.text((bx0+22,by0+12),'Şirket sunucusu — tamamen YEREL çalışır (internet / dış API yok)', font=f_lbl, fill=GREEN)

# KULLANICI
ux,uy,uw,uh = 150, 156, W-300, 78
box(ux,uy,uw,uh, (245,247,249), BORD)
ctext(W//2, uy+10, 'KULLANICI  —  Yönetici / Çalışan', f_hdr, DARK)
ctext(W//2, uy+48, 'doğal Türkçe soru yazar', f_lbl, GRAY)

# OWL arayuz
ox,oy,ow,oh = 150, 270, W-300, 64
box(ox,oy,ow,oh, TEAL_F, TEAL)
ctext(W//2, oy+16, 'OWL 2 Web Arayüzü  (Odoo istemci · PATRON sohbet + Yardım paneli)', f_inf, TEAL)
arrow(W//2, uy+uh, W//2, oy, GRAY)

# uygulama kutulari
pad=150; gap=80; colw=(W-2*pad-gap)//2; colh=380; cy=386
# PATRON (sol, yesil)
px=pad
box(px,cy,colw,colh, WHITE, GREEN, lw=4)
d.rounded_rectangle([px,cy,px+colw,cy+58], radius=18, fill=GREEN)
d.rectangle([px,cy+30,px+colw,cy+58], fill=GREEN)
ctext(px+colw//2, cy+12, 'PATRON!  —  Yönetici Karar Destek', f_hdr, WHITE)
pb=['• ReAct ajanı: düşün → araç çağır → gözlemle döngüsü',
    '• 42 salt-okunur ERP aracı (JSON Şema sözleşmesi)',
    '• 3 katmanlı anti-halüsinasyon: niyet · şema · sayı',
    '• Yönlendirme sabitleme (pin) + 3 mod (Hızlı/Oto/Agent)',
    '• Çıktı: grafik · tablo · Excel / PDF dışa aktarma']
for i,t in enumerate(pb): d.text((px+26, cy+82+i*52), t, font=f_b, fill=DARK)
# RAG (sag, mavi)
rx=pad+colw+gap
box(rx,cy,colw,colh, WHITE, BLUE, lw=4)
d.rounded_rectangle([rx,cy,rx+colw,cy+58], radius=18, fill=BLUE)
d.rectangle([rx,cy+30,rx+colw,cy+58], fill=BLUE)
ctext(rx+colw//2, cy+12, 'RAG Yardım Asistanı', f_hdr, WHITE)
rb=['• Resmî Odoo dokümanı (git clone → chunk)',
    '• nomic-embed-text · 768 boyutlu vektör',
    '• Kosinüs benzerliği → en alakalı 3 parça',
    '• Bağlam + soru → sistem istemi',
    '• Adım adım, kaynaklı Türkçe cevap']
for i,t in enumerate(rb): d.text((rx+26, cy+82+i*52), t, font=f_b, fill=DARK)

# owl -> uygulamalar oklari
arrow(W//2-180, oy+oh, px+colw//2, cy, GRAY)
arrow(W//2+180, oy+oh, rx+colw//2, cy, GRAY)

# ortak altyapi band
ix,iy,iw,ih = 150, cy+colh+96, W-300, 200
box(ix,iy,iw,ih, TEAL_F, TEAL, lw=4)
ctext(W//2, iy+14, 'ORTAK ALTYAPI', f_hdr, TEAL)
sub=[('Odoo 19 CE','Python · OWL 2 · ORM', GREEN_F, GREEN),
     ('PostgreSQL','ERP işlem verisi', AMBER_F, AMBER),
     ('Ollama — Yerel LLM','qwen2.5:7b · nomic-embed-text', BLUE_F, BLUE)]
sw=(iw-80)//3; sy=iy+66
for i,(t1,t2,fl,ln) in enumerate(sub):
    sx=ix+20+i*(sw+20)
    box(sx,sy,sw,ih-86, fl, ln, rad=14, lw=3)
    ctext(sx+sw//2, sy+22, t1, f_inf, ln)
    ctext(sx+sw//2, sy+60, t2, f_infs, DARK)

# uygulamalar -> altyapi oklari (etiketli)
arrow(px+colw//2, cy+colh, px+colw//2, iy, GREEN)
d.text((px+colw//2+14, (cy+colh+iy)//2-14), 'salt-okunur ERP sorgusu', font=f_lbl, fill=GREEN)
arrow(rx+colw//2, cy+colh, rx+colw//2, iy, BLUE)
d.text((rx+colw//2+14, (cy+colh+iy)//2-14), 'embedding · getirim · LLM', font=f_lbl, fill=BLUE)

# alt serit
ctext(W//2, by1+22, 'Hiçbir kurumsal veri dışarı çıkmaz — KVKK / GDPR uyumlu · sıfır lisans/API ücreti', f_bb, GREEN)

im.save(OUT); print('saved', OUT, im.size)
