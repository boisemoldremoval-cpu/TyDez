import math
from PIL import Image, ImageDraw, ImageFilter
SS=3  # supersample
import os
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"assets")

def canvas(w,h): 
    im=Image.new("RGBA",(w*SS,h*SS),(0,0,0,0)); return im, ImageDraw.Draw(im)
def fin(im,w,h,name):
    im=im.resize((w,h),Image.LANCZOS); im.save(f"{OUT}/{name}.png"); return im
def S(v): return int(v*SS)
def ellipse(d,cx,cy,rx,ry,fill,outline=None,ow=6):
    d.ellipse([S(cx-rx),S(cy-ry),S(cx+rx),S(cy+ry)],fill=fill,outline=outline,width=S(ow) if outline else 0)
def shade(im,cx,cy,rx,ry,dark):
    # lower-body cel shade: a darker ellipse clipped to the body ellipse
    ov=Image.new("RGBA",im.size,(0,0,0,0)); od=ImageDraw.Draw(ov)
    od.ellipse([S(cx-rx),S(cy-ry*0.1),S(cx+rx),S(cy+ry)],fill=dark)
    m=Image.new("L",im.size,0); md=ImageDraw.Draw(m)
    md.ellipse([S(cx-rx),S(cy-ry),S(cx+rx),S(cy+ry)],fill=255)
    ov.putalpha(Image.composite(ov.split()[3],Image.new("L",im.size,0),m))
    im.alpha_composite(ov)

def eye(d,x,y,r,pup=(40,30,50),look=(0,0),angry=True,glow=None):
    if glow: ellipse(d,x,y,r*1.5,r*1.5,None,None); 
    ellipse(d,x,y,r,r,(255,255,255,255),(20,20,30,255),3)
    ellipse(d,x+look[0],y+look[1],r*0.5,r*0.6,pup)
    ellipse(d,x-r*0.3,y-r*0.3,r*0.2,r*0.2,(255,255,255,255))
def brow(d,x,y,w,ang,col=(20,20,30,255)):
    d.line([S(x-w),S(y+ang),S(x+w),S(y-ang)],fill=col,width=S(7))
def crown(d,cx,y,w,col=(245,205,70),oc=(150,110,20,255)):
    pts=[(cx-w,y),(cx-w,y-14),(cx-w*0.5,y-2),(cx,y-20),(cx+w*0.5,y-2),(cx+w,y-14),(cx+w,y)]
    d.polygon([(S(a),S(b)) for a,b in pts],fill=col,outline=oc,width=S(4))
    for gx in (cx-w*0.5,cx,cx+w*0.5):
        ellipse(d,gx,y-16,4,4,(230,90,90))

def teeth(d,x0,x1,y,n=5,up=True):
    step=(x1-x0)/n
    for i in range(n):
        tx=x0+i*step; ty=y
        pts=[(tx,ty),(tx+step,ty),(tx+step/2,ty+(10 if up else -10))]
        d.polygon([(S(a),S(b)) for a,b in pts],fill=(255,255,255,255),outline=(60,60,70,255),width=S(2))

# ---------------- 1) SLUDGE KING — magenta slime monarch ----------------
def sludge(hurt=False):
    W,H=200,210; im,d=canvas(W,H); cx=100
    body=(150,40,140) if hurt else (208,74,196)
    # body blob with drips
    ellipse(d,cx,120,78,72,body,(90,20,86,255),7)
    shade(im,cx,120,78,72,(120,30,110,150))
    for dx in (-55,-20,20,55):
        ellipse(d,cx+dx,185,10,16,body,(90,20,86,255),5)
    # weak-point core (belly)
    ellipse(d,cx,150,20,20,(120,240,120,255),(40,120,40,255),4)
    ellipse(d,cx,150,9,9,(230,255,230,255))
    # eyes + brows
    e=(80,40,60)
    eye(d,cx-30,100,20,e); eye(d,cx+30,100,20,e)
    if hurt:
        d.line([S(cx-38),S(92),S(cx-22),S(108)],fill=(30,20,30,255),width=S(6)); d.line([S(cx-38),S(108),S(cx-22),S(92)],fill=(30,20,30,255),width=S(6))
    brow(d,cx-30,78,22,10); brow(d,cx+30,78,22,-10)
    # mouth
    if hurt:
        ellipse(d,cx,140,22,16,(60,20,50,255))
    else:
        d.arc([S(cx-26),S(120),S(cx+26),S(158)],200,340,fill=(60,20,50,255),width=S(7))
        teeth(d,cx-20,cx+20,132,4)
    crown(d,cx,56,44)
    return fin(im,W,H,"boss_hurt" if hurt else "boss")

# ---------------- 2) SHOWER BEAST — toothy water brute ----------------
def shower(hurt=False):
    W,H=210,190; im,d=canvas(W,H); cx=105
    body=(40,120,150) if hurt else (70,186,208)
    ellipse(d,cx,110,86,70,body,(26,80,110,255),7)
    shade(im,cx,110,86,70,(30,100,130,150))
    # fins
    for s in (-1,1):
        pts=[(cx+s*82,90),(cx+s*120,60),(cx+s*110,120)]
        d.polygon([(S(a),S(b)) for a,b in pts],fill=body,outline=(26,80,110,255),width=S(5))
    # big toothy mouth
    d.chord([S(cx-60),S(110),S(cx+60),S(170)],10,170,fill=(30,40,60,255),outline=(20,30,45,255),width=S(5))
    teeth(d,cx-50,cx+50,128,7,up=True)
    teeth(d,cx-50,cx+50,158,7,up=False)
    # eyes (angry yellow)
    eye(d,cx-34,80,19,(180,40,40),angry=True); eye(d,cx+34,80,19,(180,40,40))
    for s in (-1,1): brow(d,cx+s*34,58,22,-s*12)
    # water crest
    for dx in (-30,0,30):
        pts=[(cx+dx-12,46),(cx+dx,18),(cx+dx+12,46)]
        d.polygon([(S(a),S(b)) for a,b in pts],fill=(150,220,240,255),outline=(60,140,180,255),width=S(3))
    if hurt:
        ellipse(d,cx,150,16,16,(120,240,120,255),(40,120,40,255),3)
    return fin(im,W,H,"boss2_hurt" if hurt else "boss2")

# ---------------- 3) SPORE QUEEN — royal bee ----------------
def queen(hurt=False):
    W,H=220,200; im,d=canvas(W,H); cx=110
    body=(200,160,30) if hurt else (240,205,55)
    # wings
    for s in (-1,1):
        ov=Image.new("RGBA",im.size,(0,0,0,0)); od=ImageDraw.Draw(ov)
        x0,x1=sorted([S(cx+s*10),S(cx+s*95)])
        od.ellipse([x0,S(40),x1,S(120)],fill=(230,240,255,150),outline=(150,170,210,200),width=S(4))
        im.alpha_composite(ov)
    ellipse(d,cx,120,66,74,body,(150,110,20,255),7)
    shade(im,cx,120,66,74,(170,120,20,150))
    # black stripes
    for sy in (105,135,165):
        d.line([S(cx-60),S(sy),S(cx+60),S(sy)],fill=(30,26,20,255),width=S(14))
    # stinger
    d.polygon([(S(cx-10),S(188)),(S(cx+10),S(188)),(S(cx),S(210))],fill=(40,34,24,255))
    # head
    ellipse(d,cx,70,40,38,(50,42,30,255),(20,16,10,255),5)
    eye(d,cx-16,68,13,(230,230,255)); eye(d,cx+16,68,13,(230,230,255))
    # antennae
    for s in (-1,1):
        d.line([S(cx+s*14),S(40),S(cx+s*30),S(14)],fill=(30,26,20,255),width=S(5)); ellipse(d,cx+s*30,12,6,6,(240,205,55))
    crown(d,cx,34,34)
    if hurt:
        d.line([S(cx-22),S(60),S(cx-10),S(76)],fill=(20,16,10,255),width=S(5)); d.line([S(cx-22),S(76),S(cx-10),S(60)],fill=(20,16,10,255),width=S(5))
    return fin(im,W,H,"boss3_hurt" if hurt else "boss3")

# ---------------- 4) CRAWLOR — giant spider ----------------
def crawlor(hurt=False):
    W,H=230,190; im,d=canvas(W,H); cx=115
    body=(90,70,40) if hurt else (120,96,54)
    dark=(60,46,26,255)
    # legs
    for s in (-1,1):
        for k,ly in enumerate((70,95,120)):
            kx=cx+s*48; ex=cx+s*(110+k*6); ky=ly; midy=ly-28
            d.line([S(kx),S(ky),S((kx+ex)/2),S(midy),S(ex),S(ky+30)],fill=dark,width=S(9),joint="curve")
    # abdomen + head
    ellipse(d,cx,118,70,58,body,dark,7)
    shade(im,cx,118,70,58,(70,54,30,150))
    ellipse(d,cx,78,46,40,(80,64,38,255),dark,6)
    # cluster of glowing eyes
    for (ex,ey,r) in [(-20,72,11),(20,72,11),(-30,90,7),(30,90,7),(0,66,8)]:
        eye(d,cx+ex,ey,r,(220,60,50))
    # fangs
    for s in (-1,1):
        d.polygon([(S(cx+s*14),S(100)),(S(cx+s*4),S(100)),(S(cx+s*9),S(122))],fill=(240,240,245,255),outline=(60,60,70,255),width=S(2))
    # gold marking
    d.polygon([(S(cx-16),S(120)),(S(cx+16),S(120)),(S(cx),S(150))],fill=(240,200,70,255))
    if hurt:
        ellipse(d,cx,130,14,14,(120,240,120,255),(40,120,40,255),3)
    return fin(im,W,H,"boss4_hurt" if hurt else "boss4")

# ---------------- 5) MOLDIUS PRIME — spectral mold overlord ----------------
def moldius(hurt=False):
    W,H=220,220; im,d=canvas(W,H); cx=110
    body=(170,210,180) if hurt else (205,240,214)
    # tech halo ring
    d.arc([S(cx-80),S(30),S(cx+80),S(130)],190,350,fill=(80,220,240,220),width=S(7))
    for a in range(0,360,45):
        rx=cx+78*math.cos(math.radians(a)); ry=80+50*math.sin(math.radians(a))
        if ry<90: ellipse(d,rx,ry,5,5,(120,240,255,230))
    # ghostly body with wavy bottom
    ellipse(d,cx,100,76,78,body,(120,160,130,255),7)
    pts=[]
    for i in range(9):
        x=cx-76+i*(152/8); y=170+(14 if i%2 else -6)
        pts.append((x,y))
    pts+=[(cx+76,100),(cx-76,100)]
    d.polygon([(S(a),S(b)) for a,b in pts],fill=body,outline=(120,160,130,255))
    shade(im,cx,110,76,70,(150,190,160,120))
    # glowing green core
    ellipse(d,cx,120,24,24,(70,230,120,255),(30,150,70,255),4)
    ellipse(d,cx,120,11,11,(220,255,230,255))
    # tendrils
    for s in (-1,1):
        d.line([S(cx+s*60),S(120),S(cx+s*92),S(150),S(cx+s*78),S(188)],fill=(150,200,165,220),width=S(6),joint="curve")
    # menacing eyes
    eye(d,cx-30,86,20,(40,160,90),glow=True); eye(d,cx+30,86,20,(40,160,90),glow=True)
    for s in (-1,1): brow(d,cx+s*30,64,24,-s*8,(90,130,100,255))
    if not hurt:
        d.arc([S(cx-26),S(118),S(cx+26),S(150)],200,340,fill=(60,120,80,255),width=S(6))
    else:
        ellipse(d,cx,138,18,14,(40,90,60,255))
    return fin(im,W,H,"boss5_hurt" if hurt else "boss5")

for fn in (sludge,shower,queen,crawlor,moldius):
    fn(False); fn(True)
# boss1 attack = same as idle (reuse)
import shutil; shutil.copy(f"{OUT}/boss.png", f"{OUT}/boss_attack.png")
print("generated 5 bosses + hurt + attack")
