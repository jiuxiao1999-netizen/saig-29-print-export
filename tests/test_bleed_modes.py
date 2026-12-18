import pytest
from PIL import Image, ImageDraw

from backend.pdf.bleed import prepare


def pattern(w=18,h=10):
    image=Image.new("RGB",(w,h))
    image.putdata([(x,y,65) for y in range(h) for x in range(w)])
    return image


@pytest.mark.parametrize("b",[0,1,3,10,22])
def test_every_mirror_pixel_including_corners(b):
    image = pattern()
    out = prepare(image,18,10,b)
    def sym(pos,n):
        pos %= 2*n
        return min(pos,2*n-pos-1)
    assert out.size == (18+2*b,10+2*b)
    for y in range(out.height):
        for x in range(out.width):
            assert out.getpixel((x,y)) == image.getpixel((sym(x-b,18),sym(y-b,10)))


def test_mirror_centers_mismatched_ratio():
    out=prepare(pattern(),10,10,2)
    assert out.getpixel((2,2)) == (4,0,65)
    assert out.getpixel((11,11)) == (13,9,65)


@pytest.mark.parametrize("size", [(10,10),(20,10),(7,16)])
def test_cover_is_center_crop_not_stretch(size):
    image=pattern(100,100)
    out=prepare(image,*size,2,"cover")
    assert max(out.size)==100
    assert out.getpixel((out.width//2, out.height//2))[0:2] == pytest.approx((50,50),abs=1)
    assert all(hi<255 for _,hi in out.getextrema())


def test_contain_keeps_source_and_fills_all_margins():
    image=Image.new("RGB",(10,6),"green")
    ImageDraw.Draw(image).rectangle((2,1,7,4),fill="red")
    out=prepare(image,10,10,2,"contain")
    assert out.size==(14,14)
    assert out.crop((2,4,12,10)).tobytes()==image.tobytes()
    for x in range(14):
        for y in range(14):
            if not (2<=x<12 and 4<=y<10):
                assert out.getpixel((x,y))==(0,128,0)


def test_transparent_custom_background_and_default_margin():
    image=Image.new("RGBA",(12,12),(10,10,10,0))
    out=prepare(image,12,12,3,"contain","#001122")
    assert out.getpixel((5,5))==(0,17,34)
    assert out.getpixel((0,0))==(247,245,240)
