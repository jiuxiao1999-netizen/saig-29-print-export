import pytest

from backend.config import Problem
from backend.pdf.engine import layout, scale_den


@pytest.mark.parametrize("long,expected", [(5080,1),(5081,10),(6000,10),(12000,10),(50800,10),
                                           (50801,20),(101600,20),(101601,50),(254000,50),(254001,100),(508000,100)])
def test_smallest_supported_ratio(long,expected):
    assert scale_den(long, 90) == scale_den(90, long) == expected
    geo = layout(dict(width_mm=long, height_mm=90, bleed_mm=3))
    assert geo["scale"]["label"] == f"1:{expected}"
    assert geo["boxes_mm"]["media"][0] == -3 - 14*expected


@pytest.mark.parametrize("bad", [0, -5, 508001])
def test_invalid_lengths(bad):
    with pytest.raises(Problem):
        scale_den(20,bad)
