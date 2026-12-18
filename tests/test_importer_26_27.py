import io
import json
from zipfile import ZipFile

import pytest
import xlsxwriter
from backend.config import TABLES
from backend.importer import infer_tier, parse_table


@pytest.mark.parametrize("filename,profile,code,w,h",[
    ("参考_兼容26物料清单.xlsx","26_material_list","P01",12000,4500),
    ("参考_兼容27报价单.xlsx","27_quote_rows","Q27-01",6000,2500)])
def test_compatible_sheets(client,filename,profile,code,w,h):
    r=client.post("/api/datasets/import",files={"file":(filename,(TABLES/filename).read_bytes())})
    ds=r.json()
    assert ds["source_filename"]==filename and ds["compat_profile"]==profile
    first=ds["items"][0]
    assert (first["material_code"],first["width_mm"],first["height_mm"])==(code,w,h)
    if profile=="27_quote_rows":
        assert first["notes"]=="入口" and first["source_code"]=="R2"
        assert ds["items"][1]["material_code"]=="HN-M03"


def test_merged_headings_with_another_sheet():
    buf=io.BytesIO()
    with xlsxwriter.Workbook(buf,{"in_memory":True}) as book:
        first=book.add_worksheet("点位坐标")
        first.write_row(0,0,["编号","名称","宽","高"])
        sheet=book.add_worksheet("物料清单")
        sheet.merge_range(0,0,0,3,"峰会布置")
        sheet.write_row(4,0,["编号","名称","宽 X 深 * 高 (m)","单件规格"])
        sheet.write_row(5,0,["P1","舞台","12x4.5x0",""])
        sheet.write_row(6,0,["P1","导视","12",""])
        sheet.write_row(7,0,["","跳过","3x4x0",""])
        sheet.write_row(8,0,["P3","门头","","3.2 * 2.5"])
    profile,items=parse_table("x.xlsx",buf.getvalue())
    assert profile=="26_material_list" and len(items)==3
    assert items[0]["width_mm"]==12000 and items[0]["height_mm"]==4500
    assert items[1]["material_code"]=="P1-2"
    assert {"HEIGHT_MISSING","DUPLICATE_CODE"} <= set(items[1]["warnings"])
    assert (items[2]["width_mm"],items[2]["height_mm"])==(3200,2500)


def test_inline_strings_and_formula_cached_value():
    buf=io.BytesIO()
    with ZipFile(buf,"w") as archive:
        archive.writestr("xl/workbook.xml",'<workbook><sheets><sheet name="活动报价单"/></sheets></workbook>')
        archive.writestr("xl/worksheets/sheet1.xml","""<worksheet><sheetData>
            <row><c r="B1" t="inlineStr"><is><t>物料名称</t></is></c>
            <c r="D1" t="inlineStr"><is><t>规格长(m)</t></is></c>
            <c r="E1" t="inlineStr"><is><t>规格宽(m)</t></is></c></row>
            <row><c r="B2" t="inlineStr"><is><t>写真</t></is></c>
            <c r="D2"><f>2+4</f><v>6</v></c><c r="E2"><v>2.5</v></c></row>
            </sheetData></worksheet>""")
    profile,items=parse_table("test.xlsx",buf.getvalue())
    assert profile=="27_quote_rows"
    assert (items[0]["width_mm"],items[0]["height_mm"])==(6000,2500)


@pytest.mark.parametrize("codec",["utf8","utf-8-sig","gbk"])
def test_csv_encoding(codec):
    data="编号,品名,规格,数量\nX1,标牌,6x3m,4\n".encode(codec)
    item=parse_table("test.csv",data)[1][0]
    assert (item["name"],item["width_mm"],item["height_mm"],item["qty"])==("标牌",6000,3000,4)


@pytest.mark.parametrize("row,w,h",[
    ({"size":"6000x3000mm"},6000,3000),({"尺寸":"6000*3000"},6000,3000),
    ({"宽×高":"６０００×３０００"},6000,3000),({"width_mm":12,"height_mm":60},12,60),
    ({"宽":6.5,"高":3.5},6500,3500),({"宽":6,"高":3,"单位":"m"},6000,3000),
    ({"成品宽（mm）":"12","成品高 (mm)":"35"},12,35)])
def test_generic_aliases_json(row,w,h):
    for obj in [[{"code":"XX",**row}],{"items":[{"code":"XX",**row}]}]:
        item=parse_table("t.json",json.dumps(obj).encode())[1][0]
        assert (item["width_mm"],item["height_mm"])==(w,h)


def test_missing_27_not_fabricated():
    data="编号,物料名称,规格长(m),规格宽(m)\nP1,签到墙,6,\nP2,签到墙,4,2"
    items=parse_table("t.csv",data.encode())[1]
    assert len(items)==2 and items[0]["width_mm"]==items[0]["height_mm"]==0
    assert "SIZE_MISSING" in items[0]["warnings"]


def test_flat_26_material_uses_depth_when_height_zero():
    data="编号,名称,宽(m),深(m),高(m)\nP1,签到墙,6,2.5,0"
    profile,items=parse_table("t.csv",data.encode(),"#26")
    assert profile=="26_material_list"
    assert (items[0]["width_mm"],items[0]["height_mm"])==(6000,2500)


@pytest.mark.parametrize("name,material,tier,expected",[
    ("道旗","喷绘布","","large_format"),("导视牌","5mm雪弗板室内写真UV","","indoor_photo"),
    ("桌卡","铜版纸","","fine_print"),("手举牌","KT板裱相纸","fine_print","fine_print"),
    ("空白","","","indoor_photo")])
def test_tier_priority(name,material,tier,expected):
    warnings=[]
    assert infer_tier(name,material,tier,warnings)==expected
    assert ("TIER_INFERRED" in warnings)==(name=="空白")


@pytest.mark.parametrize("name,code",[("a.xls",415),("a.xlsx",422),("a.json",422),("a.csv",422)])
def test_bad_input(client,name,code):
    r=client.post("/api/datasets/import",files={"file":(name,b"invalid")})
    assert r.status_code==code and "error" in r.json()
