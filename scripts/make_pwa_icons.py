from PIL import Image, ImageDraw
import sys
BG=(14,21,17,255); FG=(238,243,239,255); GOLD=(186,150,83,255); GREEN=(47,179,106,255)
def draw(size, maskable=False):
    S=size*4; k=S/512.0
    sc=0.82 if maskable else 1.0         # maskable: keep the art inside the safe zone
    def P(x,y): return ((256+(x-256)*sc)*k, (256+(y-256)*sc)*k)
    im=Image.new("RGBA",(S,S),BG); d=ImageDraw.Draw(im)
    # soft green glow behind the figure
    glow=Image.new("RGBA",(S,S),(0,0,0,0)); g=ImageDraw.Draw(glow)
    for i in range(14,0,-1):
        r=(70+i*14)*k*sc; a=int(5+ (14-i)*1.2)
        g.ellipse([256*k-r,250*k-r,256*k+r,250*k+r],fill=(47,179,106,a))
    im=Image.alpha_composite(im,glow); d=ImageDraw.Draw(im)
    def cap(p,q,w,col=FG):
        a,b=P(*p),P(*q); wk=w*k*sc
        d.line([a,b],fill=col,width=int(wk))
        for c in (a,b): d.ellipse([c[0]-wk/2,c[1]-wk/2,c[0]+wk/2,c[1]+wk/2],fill=col)
    def dot(c,r,col=FG):
        x,y=P(*c); rr=r*k*sc; d.ellipse([x-rr,y-rr,x+rr,y+rr],fill=col)
    def poly(pts,col=FG): d.polygon([P(*p) for p in pts],fill=col)
    import math
    def tc(p,q,w1,w2,col=FG):
        (x1,y1),(x2,y2)=P(*p),P(*q); r1,r2=w1/2*k*sc,w2/2*k*sc
        L=math.hypot(x2-x1,y2-y1) or 1; ux,uy=(x2-x1)/L,(y2-y1)/L; nx,ny=-uy,ux
        d.polygon([(x1+nx*r1,y1+ny*r1),(x2+nx*r2,y2+ny*r2),(x2-nx*r2,y2-ny*r2),(x1-nx*r1,y1-ny*r1)],fill=col)
        d.ellipse([x1-r1,y1-r1,x1+r1,y1+r1],fill=col); d.ellipse([x2-r2,y2-r2,x2+r2,y2+r2],fill=col)
    # backboard, rim and net (gold)
    cap((392,70),(392,200),9,GOLD)
    cap((392,172),(330,172),6,GOLD)
    cap((330,172),(262,172),6,GOLD)
    for x0,x1 in ((266,276),(284,288),(302,302),(320,316),(334,326)):
        cap((x0,175),(x1,214),2.6,GOLD)
    cap((272,196),(328,196),2.6,GOLD)
    # the dunker, leaning toward the rim, both hands driving the ball down
    dot((300,128),27)                                      # ball
    tc((232,235),(262,188),28,24)                           # back arm: shoulder -> elbow
    tc((262,188),(286,150),22,18)                           # forearm to the ball
    tc((258,232),(290,190),30,24)                           # front arm: shoulder -> elbow
    tc((290,190),(308,150),22,18)
    dot((236,196),23)                                      # head, chin up
    tc((248,222),(226,300),52,34)                           # torso: broad shoulders tapering to the waist
    tc((226,300),(284,338),32,22); tc((284,338),(276,396),22,16)   # lead leg: thigh driven forward, shin down
    tc((222,306),(176,352),30,21); tc((176,352),(120,372),21,14)   # trailing leg bent back
    tc((276,396),(306,404),14,12); tc((120,372),(112,396),14,12)   # feet
    return im.resize((size,size),Image.LANCZOS).convert("RGB")
if __name__=="__main__":
    out=sys.argv[1]
    draw(512).save(out)
