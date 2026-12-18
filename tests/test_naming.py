import re

import pytest
from backend.config import Problem, TEMPLATE
from backend.naming import filename, safe_pdf, sanitize_component


def test_default_example(specimens):
    expected="HN-M01_主舞台背景板_6000x3000mm_bleed5mm_桁架喷绘布550g.pdf"
    assert filename(TEMPLATE,specimens[0],10,1,"B",set())==expected


@pytest.mark.parametrize("value,expected",[
    (" ＡＢＣ  台   卡. ","ABC-台-卡"), ('../海\\报:*?"<>|..\t\n','海报'), ("..","unnamed"),
    ("测"*100,"测"*60), ("台\u200b卡../../","台卡")])
def test_sanitize(value,expected):
    assert sanitize_component(value)==expected


def test_injected_components_never_escape(space,specimens):
    used=set()
    item={**specimens[0],"material_code":"../../舞台","name":'../名\\称:*?"<>|\n',"material":"..//.."}
    name=filename(TEMPLATE,item,10,1,"x",used)
    assert safe_pdf(space,name).resolve().parent==space
    assert not re.search(r'[/\\:*?"<>|\x00]|\.\.',name)
    other=filename(TEMPLATE,item,10,2,"x",used)
    assert other==name[:-4]+"_02.pdf"
    assert filename("{batch}_{seq}_{material_code}_{scale}.pdf",item,10,3,"A",used)=="A_03_舞台_1to10.pdf"


@pytest.mark.parametrize("attack",["../escape.pdf","..\\escape.pdf","/escape.pdf","art.png","evil\0.pdf"])
def test_path_guard(space,attack):
    with pytest.raises(Problem) as exc:
        safe_pdf(space,attack)
    assert exc.value.code=="E_PATH_TRAVERSAL"


@pytest.mark.parametrize("pattern",["{safe_name}.pdf","{material_code}.png","{material_code}_{unknown}.pdf",
                                    "../{material_code}.pdf","{material_code.__class__}.pdf","{{material_code}}.pdf"])
def test_invalid_templates(client,pattern):
    response=client.put("/api/settings",json={"naming_template":pattern})
    assert response.status_code==400 and response.json()["error"]["code"]=="E_TEMPLATE_INVALID"
