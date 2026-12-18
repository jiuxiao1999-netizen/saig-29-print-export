import re

import pytest
from PIL import Image

from backend.config import PDFS
from backend.pdf.verify_pdf import read_pdf


@pytest.mark.parametrize("idx",[0,1,6,8,9])
def test_marks_are_vector_and_clear_of_bleed_and_plate(specimens,idx):
    raw=(PDFS/specimens[idx]["filename"]).read_bytes()
    boxes, streams, _, objects = read_pdf(raw)
    content=streams[7].decode()
    assert "0.25 w" in content and content.count(" c S")==4
    assert content.count(" re f")==6 and content.count(" re S")==1
    assert "/BaseFont /Helvetica" in objects[4].decode()
    assert "BT /F1" in content and "/Plate Do" in content
    bx,by,ex,ey = boxes["bleed"]
    tx,ty,ux,uy = boxes["trim"]
    _,_,w,h = boxes["media"]
    unit=72/25.4
    lines=[]
    for row in content.splitlines():
        tokens=row.split()
        def outside(x,y):
            assert 0 < x < w and 0 < y < h
            assert x<bx-.125 or x>ex+.125 or y<by-.125 or y>ey+.125
        if " l S" in row:
            a,b,_,c,d,*_=tokens
            x,y,u,v = map(float,(a,b,c,d))
            lines.append((x,y,u,v))
            for t in [0,.25,.5,.75,1]:
                outside(x*t+u*(1-t),y*t+v*(1-t))
        elif " c" in row and "cm" not in row:
            for i in (0,2,4):
                outside(float(tokens[i]),float(tokens[i+1]))
        elif " re " in row:
            n=tokens.index("re")
            x,y,a,b=map(float,tokens[n-4:n])
            for point in [(x,y),(x+a,y),(x+a,y+b),(x,y+b),(x+a/2,y),(x,y+b/2)]:
                outside(*point)
        elif "/Plate Do" in row:
            a,_,_,b,x,y=map(float,tokens[1:7])
            assert ey < y < y+b < h
            assert tx < x < x+a < ux, "铭牌遮住了裁切线"
            pw,ph=map(int,re.search(rb"/Width (\d+) /Height (\d+)",objects[6]).groups())
            assert ph*72/b == pytest.approx(600,abs=1)
            assert pw*72/a == pytest.approx(600,abs=1)
            image=Image.frombytes("RGB",(pw,ph),streams[6])
            for j in (0,1):
                assert image.crop((25,j*ph//2,pw,(j+1)*ph//2)).getextrema()[0][0]<128
        elif "/Artwork Do" in row:
            a,_,_,b,x,y=map(float,tokens[1:7])
            assert [x,y,x+a,y+b]==pytest.approx(boxes["bleed"])
        elif " Td " in row:
            assert 0<float(tokens[7])<by-8
    assert len(lines)==16
    lengths = [round((abs(x-u)+abs(y-v))/unit,4) for x,y,u,v in lines]
    assert lengths.count(5)==8 and lengths.count(3)==8
    for x in (tx,ux):
        for y in (by-unit,ey+unit):
            assert any(abs(a-x)<1e-5 and abs(b-y)<1e-5 for a,b,c,d in lines)
