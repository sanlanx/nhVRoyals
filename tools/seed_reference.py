"""Public, named coast-guard / naval hull references.

This is a *reference catalogue*, not a live order of battle. Entries are
limited to publicly named ships and approximate public specifications. No
deployment, readiness, track or weapons-employment data is included.
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "lanhai" / "data" / "reference_vessels.json"

ROWS = [
    ("REF-CCG-3901", "中国海警 3901", "China Coast Guard 3901", "3901", "中国海警局", "CHN", "CCG-10000", "coast_guard", "2016（公开报道）", 12000, 165, 20, 25,
     "https://www.ccg.gov.cn/", 0.82, "公开报道中的万吨级海警船；舷号与基本尺度公开。"),
    ("REF-CCG-2901", "中国海警 2901", "China Coast Guard 2901", "2901", "中国海警局", "CHN", "CCG-10000", "coast_guard", "2015（公开报道）", 12000, 165, 20, 25,
     "https://www.ccg.gov.cn/", 0.78, "公开报道中的万吨级海警船；具体配置以官方为准。"),
    ("REF-CCG-5901", "中国海警 5901", "China Coast Guard 5901", "5901", "中国海警局", "CHN", "CCG-10000", "coast_guard", "2016（公开报道）", 12000, 165, 20, 25,
     "https://www.ccg.gov.cn/", 0.78, "公开报道中的万吨级海警船；具体配置以官方为准。"),
    ("REF-PCG-9701", "菲律宾海警 9701“特蕾莎·马格巴努阿”", "BRP Teresa Magbanua (9701)", "9701", "菲律宾海岸警卫队", "PHL", "PCG-OPV-2200", "coast_guard", "2022", 2200, 97, 14, 24,
     "https://www.pcg.gov.ph/", 0.86, "菲律宾海岸警卫队公开命名舰；用于公开参考，不表示实时部署。"),
    ("REF-PCG-9702", "菲律宾海警 9702“梅尔乔拉·阿基诺”", "BRP Melchora Aquino (9702)", "9702", "菲律宾海岸警卫队", "PHL", "PCG-OPV-2200", "coast_guard", "2022", 2200, 97, 14, 24,
     "https://www.pcg.gov.ph/", 0.84, "公开命名舰；具体配置以官方为准。"),
    ("REF-PCG-8301", "菲律宾海警 8301“加布里埃拉·西朗”", "BRP Gabriela Silang (8301)", "8301", "菲律宾海岸警卫队", "PHL", "PCG-OPV-2200", "coast_guard", "2019", 2200, 97, 14, 24,
     "https://www.pcg.gov.ph/", 0.76, "公开命名舰；舰级归类为近似值。"),
    ("REF-PN-150", "菲律宾海军 150“何塞·黎刹”", "BRP Jose Rizal (150)", "150", "菲律宾海军", "PHL", "PN-JOSERIZAL", "navy", "2020", 2600, 107, 14, 25,
     "https://www.navy.mil.ph/", 0.84, "公开命名舰；仅作参考，不包含作战系统参数。"),
    ("REF-PN-151", "菲律宾海军 151“安东尼奥·卢纳”", "BRP Antonio Luna (151)", "151", "菲律宾海军", "PHL", "PN-JOSERIZAL", "navy", "2021", 2600, 107, 14, 25,
     "https://www.navy.mil.ph/", 0.84, "公开命名舰；仅作参考，不包含作战系统参数。"),
    ("REF-USCG-750", "美国海警“伯索夫”号", "USCGC Bertholf (WMSL-750)", "WMSL-750", "美国海岸警卫队", "USA", "USCG-LEGEND", "coast_guard", "2008", 4500, 127, 16, 28,
     "https://www.uscg.mil/", 0.86, "公开命名舰；传奇级国家安全巡逻舰首舰。"),
    ("REF-USCG-752", "美国海警“斯特拉顿”号", "USCGC Stratton (WMSL-752)", "WMSL-752", "美国海岸警卫队", "USA", "USCG-LEGEND", "coast_guard", "2012", 4500, 127, 16, 28,
     "https://www.uscg.mil/", 0.84, "公开命名舰；具体部署不在此库中。"),
    ("REF-USCG-755", "美国海警“芒罗”号", "USCGC Munro (WMSL-755)", "WMSL-755", "美国海岸警卫队", "USA", "USCG-LEGEND", "coast_guard", "2017", 4500, 127, 16, 28,
     "https://www.uscg.mil/", 0.84, "公开命名舰；具体部署不在此库中。"),
    ("REF-JCG-PLH31", "日本海保“敷岛”号", "JCG Shikishima (PLH-31)", "PLH-31", "日本海上保安厅", "JPN", "JCG-SHIKISHIMA", "coast_guard", "1992", 6500, 150, 16, 25,
     "https://www.kaiho.mlit.go.jp/", 0.8, "公开命名巡逻舰；仅作参考。"),
    ("REF-JCG-PLH32", "日本海保“秋津岛”号", "JCG Akitsushima (PLH-32)", "PLH-32", "日本海上保安厅", "JPN", "JCG-SHIKISHIMA", "coast_guard", "2013", 6500, 150, 16, 25,
     "https://www.kaiho.mlit.go.jp/", 0.8, "公开命名巡逻舰；仅作参考。"),
    ("REF-VCG-8001", "越南海警 8001", "Vietnam Coast Guard CSB 8001", "8001", "越南海警", "VNM", "VCG-DN2000", "coast_guard", "2014（公开报道）", 2500, 90, 14, 21,
     "https://www.vcg.gov.vn/", 0.72, "公开报道中的 DN2000 型巡逻舰；具体配置以官方为准。"),
    ("REF-VCG-8002", "越南海警 8002", "Vietnam Coast Guard CSB 8002", "8002", "越南海警", "VNM", "VCG-DN2000", "coast_guard", "2015（公开报道）", 2500, 90, 14, 21,
     "https://www.vcg.gov.vn/", 0.7, "公开报道中的 DN2000 型巡逻舰；具体配置以官方为准。"),
]


def main():
    rows = []
    for (rid, name, en, hull, operator, country, class_id, typ, commissioned, disp, length, beam, speed,
         url, conf, note) in ROWS:
        rows.append({
            "id": rid, "name": name, "name_en": en, "hull": hull,
            "operator": operator, "flag": country, "class_id": class_id, "category": typ,
            "commissioned": commissioned, "displacement_t": disp, "length_m": length,
            "beam_m": beam, "max_speed_kn": speed,
            "source_url": url, "source_ids": ["S-PUBLIC", "S-CLASS"],
            "confidence": conf, "data_status": "public_reference", "synthetic": False,
            "track": None, "note": note,
        })
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"reference_vessels={len(rows)}")


if __name__ == "__main__":
    main()
