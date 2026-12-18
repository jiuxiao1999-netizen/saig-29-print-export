"""Original full-resolution geometric artwork for the festival print set."""
import sys
import time
from math import ceil
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.config import SAMPLES, TIERS
from backend.pdf.fonts import font, check_text
from generate_tables import SUMMIT

GREEN, MILK, RED = "#0B4F4A", "#F7F3EA", "#FF6B4A"
MINT, GOLD, DARK = "#93E4C3", "#FFCA67", "#092F31"
Image.MAX_IMAGE_PIXELS = 165_000_000


class Poster:
    """Layout units are 1/1000 of the width. Paint directly into final pixels."""
    def __init__(self, size, bg):
        self.img = Image.new("RGB", size, bg)
        self.d = ImageDraw.Draw(self.img)
        self.s = size[0]/1000
        self.h = size[1]/self.s
        self.bg = bg
        self.ink = GREEN if bg in (MILK, GOLD, MINT) else MILK

    def pt(self, x, y):
        return round(x*self.s), round(y*self.s)

    def rect(self, a, b, c, d, fill):
        self.d.rectangle([self.pt(a, b), self.pt(c, d)], fill=fill)

    def line(self, points, color, size=2):
        self.d.line([self.pt(*p) for p in points], fill=color, width=max(1, round(self.s*size)), joint="curve")

    def circle(self, x, y, r, color, stroke=0):
        self.d.ellipse([self.pt(x-r, y-r), self.pt(x+r, y+r)], fill=None if stroke else color,
                       outline=color, width=max(1, round(stroke*self.s)))

    def label(self, x, y, size, text, color=None, width=880, anchor="lm", light=False):
        face = font(round(size*self.s), light)
        if face.getlength(text) > width*self.s:
            face = font(round(face.size * width*self.s / face.getlength(text)), light)
        check_text(face, text)
        self.d.text(self.pt(x, y), text, anchor=anchor, font=face, fill=color or self.ink)

    def bird(self, x, y, r):
        def pt(a, b):
            return x+r*a, y+r*b

        def poly(color, *points):
            self.d.polygon([self.pt(*pt(a, b)) for a, b in points], fill=color)
        self.circle(x, y, .78*r, RED if self.bg != RED else GOLD)
        for j in range(4):
            self.circle(x, y, (.84+j*.056)*r, self.ink, .004*r)
        # Fan of wings, angular breast, tail feathers and tapered bill.
        poly(DARK, (-.12,.16),(-.85,.87),(.29,.31),(.44,-.11))
        poly(MINT, (-.14,.17),(-.52,.92),(.21,.39))
        poly(MILK, (.10,.20),(-.39,-.95),(-.72,-.16),(-.28,.20))
        poly(GREEN, (.12,.24),(-1.01,-.62),(-.87,.08),(-.24,.35))
        for j in range(7):
            self.line([pt(.05,.22),pt(-.98+.022*j,-.55+.10*j)], MINT, .008*r)
        poly(GOLD, (.05,.25),(.22,-.22),(.52,-.03),(.27,.32),(-.27,.40))
        self.circle(*pt(.34,-.14),.196*r,DARK)
        poly(DARK, (.45,-.25),(1.07,-.45),(.46,-.13))
        self.circle(*pt(.39,-.195),.037*r,MILK)
        self.circle(*pt(.40,-.195),.019*r,DARK)

    def top(self, section, small=False):
        size = 18 if small else 32
        self.circle(60, 57, size*.52, RED if self.bg!=RED else DARK)
        self.label(90, 56, size, "蜂鸟创意    SAIG 2026")
        self.label(940, 56, size*.92, section, anchor="rm")
        self.line([(55, 95),(945,95)], self.ink, 1.8)

    def footer(self, code, w, h):
        self.line([(55,self.h-83),(945,self.h-83)], self.ink)
        self.label(55, self.h-51, 21, f"{code}    /    V.01    /    {w} × {h} mm")
        self.label(945, self.h-51, 21, "WUHAN   ·   JIANG'AN", anchor="rm")

    def title(self, y, size=134):
        self.label(52, y, size, "城市灵感季")
        self.label(58, y+size*.79, size*.235, "CITY  INSPIRATION  FESTIVAL", light=True)


def design(i, size, code, w, h):
    p = Poster(size, [GREEN, MILK, RED, MILK, GREEN, MINT, GREEN, GOLD, MILK, GREEN][i-1])
    if i in (1,2):
        p.top("01    /    MAIN STAGE" if i==1 else "02    /    CHECK IN", True)
        if i==1:
            p.title(229, 94)
            p.label(58, 372, 22, "武汉  ·  江岸区      /      蜂鸟创意主办", MINT)
            p.bird(766,258,146)
        else:
            p.label(52,171,68,"签到留影   /   HELLO",width=650)
            p.label(56,235,24,"城市灵感季    CITY INSPIRATION FESTIVAL")
            p.bird(821,203,92)
            p.rect(55,310,945,488,"#FFFFFF")
            p.label(75,337,16,"签名区    /    YOUR SIGNATURE", GREEN)
    elif i==3:
        p.top("03  /  OPEN AIR")
        p.title(245)
        p.bird(491,789,370)
        p.label(500,1248,45,"江岸集合    ·    一起向新",anchor="mm")
    elif i==4:
        p.top("04  /  PROGRAM")
        p.title(245)
        p.bird(500,848,375)
        p.label(55,1380,84,"今日议程")
        for j,(clock,event) in enumerate([("09:00","来宾签到"),("10:00","城市对谈"),("14:30","创意共创"),("16:30","江岸漫步")]):
            y=1520+j*155
            p.line([(55,y-70),(945,y-70)],GREEN)
            p.label(55,y,55,clock,RED)
            p.label(368,y,57,event)
        p.rect(55,2140,945,2490,GREEN)
        p.label(92,2255,56,"相约江岸",MILK)
        p.label(92,2370,30,"二维码预留位   /   DEMO",MINT)
        for a in range(17):
            for b in range(17):
                if (a*a+b*5+a*b)%7 < 3:
                    p.rect(632+a*16,2180+b*16,648+a*16,2196+b*16,MILK)
    elif i==5:
        p.top("05  /  EXHIBITION")
        p.label(55,261,44,"CITY   /   INSPIRATION   /   FESTIVAL",MINT)
        for j,word in enumerate(("城市","灵感季")):
            p.label(45,525+320*j,295,word)
        p.bird(503,1540,440)
        p.label(56,2176,85,"在江岸，遇见灵感")
        p.label(60,2310,44,"WUHAN    /    2026",MINT)
    elif i==6:
        p.top("06  /  FLAG")
        p.bird(493,600,397)
        p.title(1160)
        p.label(54,1350,26,"双面同稿   /   TWO SIDES")
    elif i==7:
        p.top("07  /  WAYFINDING")
        p.title(251)
        p.bird(494,740,292)
        for j,(zh,en,direction) in enumerate([("主会场","MAIN STAGE",1),("签到区","CHECK IN",-1),("休息区","LOUNGE",1)]):
            y=1234+j*243
            p.line([(55,y-120),(945,y-120)],MINT)
            p.label(55,y-25,84,zh)
            p.label(57,y+57,32,en,MINT)
            p.line([(795-104*direction,y),(795+104*direction,y)],RED,22)
            p.line([(795+25*direction,y-80),(795+105*direction,y),(795+25*direction,y+80)],RED,22)
    elif i==8:
        p.top("08  /  GROUP 01")
        p.bird(495,530,345)
        p.label(500,1030,215,"跟我走",anchor="mm")
        p.label(500,1205,74,"01   /   THIS WAY",anchor="mm")
        p.label(500,1325,33,"城市灵感季    CITY INSPIRATION FESTIVAL",anchor="mm")
    elif i==9:
        p.top("09  /  RESERVED")
        p.bird(500,408,250)
        p.line([(55,p.h/2),(945,p.h/2)],GREEN,1)
        p.label(500,827,49,"城市灵感季   /   SAIG 2026",anchor="mm")
        p.label(500,1042,195,"嘉宾席",anchor="mm")
        p.label(500,1228,53,"G U E S T    /    0 1",RED,anchor="mm")
    else:
        p.circle(500,80,31,MINT,5)
        p.label(500,175,35,"挂绳孔位    /    SAIG 2026",anchor="mm")
        p.bird(495,508,265)
        p.label(500,890,51,"蜂鸟创意    /    城市灵感季",anchor="mm")
        p.rect(55,980,945,1302,RED)
        p.label(500,1104,152,"工作证",MILK,anchor="mm")
        p.label(500,1240,49,"S T A F F     /     0 1",MILK,anchor="mm")
    p.footer(code,w,h)
    return p.img


def main():
    SAMPLES.mkdir(parents=True,exist_ok=True)
    sheet=Image.new("RGB",(1500,1780),MILK)
    d=ImageDraw.Draw(sheet)
    d.text((40,34),"城市灵感季    /    SAIG 2026   ·   印前样稿索引",font=font(44),fill=GREEN)
    for i,(name,w,h,_,_,tier,_) in enumerate([*SUMMIT,("签到墙低分测试",4000,2400,"","","large_format",1)],1):
        start=time.monotonic()
        code=f"HN-M{i:02}" if i<11 else "HN-TEST-LOW"
        size=tuple(ceil(v/25.4*TIERS[tier]["dpi_threshold"]*1.02) for v in (w,h))
        if i==7:
            size=(7110,14220)
        if i==11:
            size=(320,240)
            p=Poster(size,MILK)
            p.bird(500,247,188)
            p.label(500,519,74,"签到墙 · 低分测试",anchor="mm")
            p.label(500,639,45,"320 × 240 PX   /   FAIL",RED,anchor="mm")
            image=p.img
        else:
            image=design(i,size,code,w,h)
        target=SAMPLES/f"{code}_{name}.png"
        image.save(target,compress_level=5)
        image.thumbnail((447,332),Image.Resampling.LANCZOS)
        x,y=250+(i-1)%3*500,295+(i-1)//3*410
        sheet.paste(image,(x-image.width//2,y-image.height//2))
        d.text((x,y+191),f"{code}   {name}    /    {size[0]} × {size[1]}",font=font(18),anchor="mm",fill=GREEN)
        image.close()
        elapsed=time.monotonic()-start
        print(target.name,size,target.stat().st_size,round(elapsed,2),flush=True)
        if elapsed>60:
            raise RuntimeError("单稿生成超过 60 秒")
    sheet.save(SAMPLES/"preview_contact_sheet.png")


if __name__=="__main__":
    main()
