"""Build the two public worksheets and the two interoperability fixtures offline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.config import TABLES, TIERS
from backend.excel_io import csv_bytes, workbook

HEAD = ["物料编号", "名称", "成品宽(mm)", "成品高(mm)", "材质", "后道工艺", "档位", "出血(mm)", "色彩模式", "数量"]
L, I, F = "large_format", "indoor_photo", "fine_print"
SUMMIT = [
    ("主舞台背景板", 6000, 3000, "桁架喷绘布550g", "四周包边打扣眼", L, 1),
    ("签到墙", 4000, 2400, "桁架喷绘布550g", "包边", L, 1),
    ("桁架喷绘", 3200, 4500, "户外喷绘布", "打扣", L, 2),
    ("X展架", 600, 1600, "PP背胶+相纸覆膜", "X架", I, 4),
    ("易拉宝", 800, 2000, "PP背胶+相纸覆膜", "铝合金底座", I, 2),
    ("吊旗", 600, 900, "室内写真双面", "穿杆", I, 8),
    ("导视牌", 1200, 2400, "5mm雪弗板室内写真UV", "裁切", I, 3),
    ("手举牌", 300, 450, "5mm KT板裱相纸", "裁切", F, 6),
    ("桌卡", 210, 297, "300g铜版纸", "压痕对折", F, 12),
    ("工作证", 90, 130, "0.76mm PVC卡", "圆角模切", F, 80),
]
OUTDOOR = [
    ("主背景板", 5000, 3000, "户外喷绘布", "包边打扣", L, 1),
    ("道旗", 600, 1500, "户外刀旗布", "穿杆", L, 10),
    ("导视牌", 600, 1800, "防水写真", "裱板", I, 4),
    ("桌牌", 210, 297, "300g铜版纸", "对折", F, 6),
    ("街区横幅", 9000, 1200, "户外喷绘布", "包边", L, 1),
    ("入口易拉宝", 800, 2000, "PP背胶", "覆膜", I, 2),
]


def rows(data, prefix):
    colors = {L: "喷绘机保真·建议sRGB转设备色", I: "写真设备色", F: "建议CMYK打样"}
    return [HEAD] + [[f"HN-{prefix}{i:02}", name, w, h, material, finish, tier, TIERS[tier]["bleed_mm"],
                      colors[tier], qty] for i, (name, w, h, material, finish, tier, qty) in enumerate(data, 1)]


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    for title, table in [("峰会标准10项", rows(SUMMIT, "M")), ("巴公房子户外示例", rows(OUTDOOR, "O"))]:
        (TABLES / (title + ".csv")).write_bytes(csv_bytes(table))
        (TABLES / (title + ".xlsx")).write_bytes(workbook({title: table}))
    (TABLES / "参考_兼容26物料清单.xlsx").write_bytes(workbook({"物料清单": [
        ["编号", "名称", "宽 × 深 × 高 (m)", "材质", "数量", "单位", "单件规格", "人工校对", "校对备注"],
        ["P01", "主舞台背景板", "12 × 4.5 × 0", "桁架喷绘布", 1, "套", "12×4.5×0 m", "通过", ""],
        ["P02", "签到墙", "6 × 2.5 × 0", "喷绘布", 1, "套", "6×2.5×0 m", "通过", ""],
    ]}))
    (TABLES / "参考_兼容27报价单.xlsx").write_bytes(workbook({"活动报价单": [
        ["编号", "点位编号", "点位名称", "物料名称", "计价方式", "规格长(m)", "规格宽(m)", "申报面积(㎡)",
         "数量", "单位", "申报单价(元)", "申报小计(元)", "备注"],
        ["R2", "P02", "入口", "签到墙", "面积", 6, 2.5, 15, 1, "套", 50, 750, ""],
        ["HN-M03", "P03", "外场", "桁架喷绘", "面积", 3.2, 4.5, 14.4, 2, "套", 50, 1440, ""],
    ]}))


if __name__ == "__main__":
    main()
