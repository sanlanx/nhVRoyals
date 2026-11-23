"""Curated, public-source seed data for countries, features and sea-area divisions.

Coordinates are approximate public gazetteer values (typically 0.01-0.05 deg).
Sovereignty positions are recorded as competing public claims; this dataset does
not adjudicate sovereignty and must not be used as an operational target list.
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "lanhai" / "data"
OUT.mkdir(parents=True, exist_ok=True)

COUNTRIES = [
    {
        "id": "CHN", "name": "中国", "name_en": "China", "region": "南海沿岸国",
        "capital": "北京", "coast": "中国大陆南部、海南岛、西沙群岛、南沙群岛等",
        "maritime_agency": "中国海警局（China Coast Guard）",
        "navy": "中国人民解放军海军", "claim_position": "对南海诸岛及其附近海域拥有主权和海洋权益；主张通过直接谈判协商解决争议。",
        "claim_features": ["西沙群岛", "南沙群岛", "中沙群岛", "黄岩岛"], "iso3": "CHN",
        "lat": 39.9, "lon": 116.4, "color": "#e8b45a", "status": "沿岸国 / 声索方",
        "sources": ["S-UNCLOS", "S-NPC", "S-NE"],
    },
    {
        "id": "VNM", "name": "越南", "name_en": "Vietnam", "region": "南海沿岸国",
        "capital": "河内", "coast": "北部湾、越南中部沿岸、南沙部分岛礁",
        "maritime_agency": "越南海警（Vietnam Coast Guard, VCG）",
        "navy": "越南人民海军", "claim_position": "对西沙、南沙群岛及相关海域主张主权和海洋权益。",
        "claim_features": ["西沙群岛", "南沙群岛"], "iso3": "VNM",
        "lat": 21.0, "lon": 105.8, "color": "#e06f61", "status": "沿岸国 / 声索方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "PHL", "name": "菲律宾", "name_en": "Philippines", "region": "南海沿岸国",
        "capital": "马尼拉", "coast": "吕宋岛、巴拉望岛、棉兰老岛及南海群岛部分岛礁",
        "maritime_agency": "菲律宾海岸警卫队（Philippine Coast Guard, PCG）",
        "navy": "菲律宾海军", "claim_position": "对卡拉延群岛（部分南沙岛礁）及黄岩岛主张主权；2016年提起并接受南海仲裁案裁决。",
        "claim_features": ["仁爱礁", "中业岛", "西月岛", "马欢岛", "费信岛", "北子岛", "司令礁", "黄岩岛"], "iso3": "PHL",
        "lat": 14.6, "lon": 121.0, "color": "#5aa7ff", "status": "沿岸国 / 声索方",
        "sources": ["S-UNCLOS", "S-PCA"],
    },
    {
        "id": "MYS", "name": "马来西亚", "name_en": "Malaysia", "region": "南海沿岸国",
        "capital": "吉隆坡", "coast": "马来半岛东岸、沙巴、砂拉越",
        "maritime_agency": "马来西亚海事执法局（MMEA）",
        "navy": "马来西亚皇家海军", "claim_position": "对南沙南部部分岛礁及大陆架主张权利；主张依据UNCLOS划界。",
        "claim_features": ["弹丸礁", "南海礁", "光星仔礁", "簸箕礁", "南通礁"], "iso3": "MYS",
        "lat": 3.1, "lon": 101.7, "color": "#7bd6a4", "status": "沿岸国 / 声索方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "BRN", "name": "文莱", "name_en": "Brunei", "region": "南海沿岸国",
        "capital": "斯里巴加湾", "coast": "婆罗洲北岸",
        "maritime_agency": "文莱海事执法机构",
        "navy": "文莱皇家海军", "claim_position": "主张与马来西亚、中国存在重叠的大陆架/专属经济区权利。",
        "claim_features": ["南通礁附近海域"], "iso3": "BRN",
        "lat": 4.9, "lon": 114.9, "color": "#b58cff", "status": "沿岸国 / 声索方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "IDN", "name": "印度尼西亚", "name_en": "Indonesia", "region": "南海沿岸国",
        "capital": "雅加达", "coast": "苏门答腊、加里曼丹、廖内群岛、纳土纳群岛",
        "maritime_agency": "印度尼西亚海岸警卫队（Bakamla）",
        "navy": "印度尼西亚海军", "claim_position": "不主张南沙岛礁主权，但主张纳土纳群岛专属经济区；不承认中国南海断续线主张。",
        "claim_features": ["北纳土纳海域"], "iso3": "IDN",
        "lat": -6.2, "lon": 106.8, "color": "#66d9e8", "status": "沿岸国 / 非岛礁声索方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "TWN", "name": "台湾地区", "name_en": "Taiwan region", "region": "南海沿岸地区",
        "capital": "台北", "coast": "台湾岛、澎湖、东沙、太平岛",
        "maritime_agency": "台湾地区海巡署",
        "navy": "台湾地区海军", "claim_position": "对南海诸岛及相关海域主张权利；实际控制太平岛、东沙岛。",
        "claim_features": ["太平岛", "东沙岛"], "iso3": "TWN",
        "lat": 25.0, "lon": 121.5, "color": "#ff9f6e", "status": "沿岸地区 / 声索方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "SGP", "name": "新加坡", "name_en": "Singapore", "region": "东南亚海事枢纽",
        "capital": "新加坡", "coast": "马六甲海峡东端",
        "maritime_agency": "新加坡海事及港务管理局（MPA）",
        "navy": "新加坡海军", "claim_position": "非南海岛礁声索方；关注航行自由与供应链安全。",
        "claim_features": [], "iso3": "SGP",
        "lat": 1.35, "lon": 103.8, "color": "#9fb4c7", "status": "利益攸关方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "THA", "name": "泰国", "name_en": "Thailand", "region": "东南亚",
        "capital": "曼谷", "coast": "泰国湾",
        "maritime_agency": "泰国海事执法指挥中心",
        "navy": "泰国皇家海军", "claim_position": "非南海岛礁声索方；东盟成员国。",
        "claim_features": [], "iso3": "THA",
        "lat": 13.75, "lon": 100.5, "color": "#9fb4c7", "status": "利益攸关方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "KHM", "name": "柬埔寨", "name_en": "Cambodia", "region": "东南亚",
        "capital": "金边", "coast": "泰国湾",
        "maritime_agency": "柬埔寨海事执法机构",
        "navy": "柬埔寨皇家海军", "claim_position": "非南海岛礁声索方；东盟成员国。",
        "claim_features": [], "iso3": "KHM",
        "lat": 11.55, "lon": 104.9, "color": "#9fb4c7", "status": "利益攸关方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "LAO", "name": "老挝", "name_en": "Laos", "region": "东南亚内陆国",
        "capital": "万象", "coast": "内陆国",
        "maritime_agency": "无",
        "navy": "无海军", "claim_position": "内陆国；东盟成员国。",
        "claim_features": [], "iso3": "LAO",
        "lat": 17.97, "lon": 102.6, "color": "#9fb4c7", "status": "利益攸关方",
        "sources": ["S-NE"],
    },
    {
        "id": "USA", "name": "美国", "name_en": "United States", "region": "域外国家",
        "capital": "华盛顿", "coast": "非南海沿岸国",
        "maritime_agency": "美国海岸警卫队（USCG）",
        "navy": "美国海军", "claim_position": "非声索方；声称维护航行自由，定期开展“航行自由行动”。",
        "claim_features": [], "iso3": "USA",
        "lat": 38.9, "lon": -77.0, "color": "#b9c6d4", "status": "域外行动方",
        "sources": ["S-UNCLOS", "S-DOD"],
    },
    {
        "id": "JPN", "name": "日本", "name_en": "Japan", "region": "域外国家",
        "capital": "东京", "coast": "非南海沿岸国",
        "maritime_agency": "日本海上保安厅（JCG）",
        "navy": "日本海上自卫队", "claim_position": "非声索方；关注航行安全与海上能力建设合作。",
        "claim_features": [], "iso3": "JPN",
        "lat": 35.7, "lon": 139.7, "color": "#b9c6d4", "status": "域外行动方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
    {
        "id": "AUS", "name": "澳大利亚", "name_en": "Australia", "region": "域外国家",
        "capital": "堪培拉", "coast": "非南海沿岸国",
        "maritime_agency": "澳大利亚边防局（ABF）",
        "navy": "澳大利亚皇家海军", "claim_position": "非声索方；开展联合巡航与地区能力建设。",
        "claim_features": [], "iso3": "AUS",
        "lat": -35.3, "lon": 149.1, "color": "#b9c6d4", "status": "域外行动方",
        "sources": ["S-UNCLOS", "S-NE"],
    },
]

# id, zh, en, type, lat, lon, claimants, controller, since, entitlement, facilities, note, value, confidence
FEATURES = [
    ("F-HUANGYAN", "黄岩岛", "Scarborough Shoal", "atoll", 15.15, 117.75, ["CHN", "TWN", "PHL"], "CHN", "2012", "low_tide",
     "潟湖、礁门、渔业值守与避风条件（公开报道）", "2016年仲裁庭认定黄岩岛为低潮高地，不能产生专属经济区；中国政府不接受、不承认该裁决。", "高", 0.92),
    ("F-RENAI", "仁爱礁", "Second Thomas Shoal", "reef", 9.75, 115.85, ["CHN", "TWN", "PHL", "VNM"], "PHL", "1999", "low_tide",
     "菲律宾以报废登陆舰“马德雷山”号坐滩并维持少量人员驻守（公开资料）", "中菲围绕补给与现场管控多次发生对峙；各方对法律地位立场不同。", "高", 0.95),
    ("F-XIANBIN", "仙宾礁", "Sabina Shoal", "reef", 9.75, 116.55, ["CHN", "PHL"], "NONE", "—", "low_tide",
     "无人驻守；2024年以来双方海警船在附近海域常态化出现（公开报道）", "礁盘周边出现锚泊、补给与执法对峙；法律地位存在争议。", "高", 0.88),
    ("F-MEIJI", "美济礁", "Mischief Reef", "atoll", 9.90, 115.53, ["CHN", "PHL"], "CHN", "1995", "artificial",
     "人工岛、港池、灯塔、渔民服务中心等（公开报道）", "中国实际控制并建设；菲律宾主张其位于卡拉延群岛范围内。", "高", 0.93),
    ("F-YONGSHU", "永暑礁", "Fiery Cross Reef", "reef", 9.55, 112.90, ["CHN", "TWN", "VNM"], "CHN", "1988", "artificial",
     "人工岛、跑道、医院、灯塔、港池（公开报道）", "中国实际控制；越南主张主权。", "高", 0.94),
    ("F-ZHUBI", "渚碧礁", "Subi Reef", "reef", 10.92, 114.07, ["CHN", "PHL", "VNM", "TWN"], "CHN", "1988", "artificial",
     "人工岛、跑道、港池、灯塔（公开报道）", "中国实际控制；菲律宾、越南主张主权。", "高", 0.94),
    ("F-YONGXING", "永兴岛", "Woody Island", "island", 16.83, 112.34, ["CHN", "TWN", "VNM"], "CHN", "1956", "island_full",
     "政府驻地、机场、港口、医院、海水淡化（公开资料）", "西沙群岛最大岛屿，中国实际控制；越南主张主权。", "高", 0.96),
    ("F-TAIPING", "太平岛", "Itu Aba", "island", 10.38, 114.37, ["CHN", "TWN", "VNM", "PHL"], "TWN", "1956", "island_full",
     "跑道、码头、淡水与医疗设施（公开资料）", "南沙群岛最大自然岛，台湾地区实际控制；各方均主张权利。", "高", 0.94),
    ("F-ZHONGYE", "中业岛", "Thitu Island", "island", 11.45, 114.28, ["CHN", "TWN", "PHL", "VNM"], "PHL", "1971", "island_full",
     "机场、码头、学校、渔民定居点（公开资料）", "菲律宾实际控制，称Pag-asa岛；中国、越南主张主权。", "高", 0.95),
    ("F-NANWEI", "南威岛", "Spratly Island", "island", 8.64, 111.92, ["CHN", "TWN", "VNM", "PHL"], "VNM", "1974", "island_full",
     "跑道、港口、驻守设施（公开资料）", "越南实际控制；中国、菲律宾、台湾地区主张权利。", "高", 0.93),
    ("F-DANWAN", "弹丸礁", "Swallow Reef", "atoll", 7.37, 113.82, ["CHN", "TWN", "MYS", "VNM"], "MYS", "1983", "low_tide",
     "潜水度假村、跑道、码头（公开资料）", "马来西亚实际控制，称Layang-Layang；中国、越南、台湾地区主张权利。", "中", 0.91),
    ("F-ZENGMI", "曾母暗沙", "James Shoal", "submerged", 3.58, 112.28, ["CHN", "MYS", "BRN"], "NONE", "—", "submerged",
     "完全淹没，无常驻设施", "中国主张位于其南海权利范围内；马来西亚主张位于其大陆架范围内。", "中", 0.87),
    ("F-WANAN", "万安滩", "Vanguard Bank", "bank", 7.50, 109.50, ["CHN", "VNM"], "NONE", "—", "submerged",
     "油气勘探区块、钻井平台与补给活动（公开报道）", "中越围绕油气勘探多次发生对峙；该区域法律地位与划界主张重叠。", "高", 0.88),
    ("F-LILE", "礼乐滩", "Reed Bank", "bank", 11.20, 116.80, ["CHN", "PHL"], "NONE", "—", "submerged",
     "天然气勘探区块、地震勘探作业（公开报道）", "菲律宾主张位于其专属经济区；中国主张主权权利；法律立场分歧明显。", "高", 0.89),
    ("F-TIEXIAN", "铁线礁", "Sandy Cay", "cay", 11.05, 114.28, ["CHN", "TWN", "PHL", "VNM"], "NONE", "—", "low_tide",
     "沙洲，无常驻设施；2024年出现登礁采样活动（公开报道）", "靠近中业岛，现场执法与主权表达高度敏感。", "高", 0.9),
    ("F-SILING", "司令礁", "Commodore Reef", "reef", 8.38, 115.23, ["CHN", "PHL", "VNM", "TWN"], "PHL", "1980", "low_tide",
     "菲律宾驻守设施（公开资料）", "菲律宾实际控制，称Rizal Reef；中国、越南主张主权。", "中", 0.88),
    ("F-XINYI", "信义礁", "First Thomas Shoal", "reef", 9.35, 115.95, ["CHN", "PHL"], "NONE", "—", "low_tide",
     "无人驻守", "位于仁爱礁与仙宾礁之间，是补给与巡逻航线敏感节点。", "中", 0.85),
    ("F-BISHENG", "毕生礁", "Pearson Reef", "reef", 8.95, 113.70, ["CHN", "VNM", "TWN", "PHL"], "VNM", "1988", "low_tide",
     "越南驻守设施、灯塔（公开资料）", "越南实际控制；中国、菲律宾、台湾地区主张权利。", "中", 0.88),
    ("F-LIUMEN", "六门礁", "Alison Reef", "reef", 8.83, 114.00, ["CHN", "VNM"], "VNM", "1988", "low_tide",
     "越南驻守设施（公开资料）", "越南实际控制；中国主张主权。", "中", 0.86),
    ("F-NANHUA", "南华礁", "Cornwallis South Reef", "reef", 8.72, 114.18, ["CHN", "VNM"], "VNM", "1988", "low_tide",
     "越南驻守设施（公开资料）", "越南实际控制；中国主张主权。", "中", 0.86),
    ("F-DONG", "东礁", "East Reef", "reef", 8.82, 112.60, ["CHN", "VNM"], "VNM", "1988", "low_tide",
     "越南驻守设施（公开资料）", "越南实际控制；中国主张主权。", "中", 0.85),
    ("F-XI", "西礁", "West Reef", "reef", 8.83, 112.20, ["CHN", "VNM"], "VNM", "1988", "low_tide",
     "越南驻守设施（公开资料）", "越南实际控制；中国主张主权。", "中", 0.85),
    ("F-ZHONG", "中礁", "Central Reef", "reef", 8.75, 112.35, ["CHN", "VNM"], "VNM", "1988", "low_tide",
     "越南驻守设施（公开资料）", "越南实际控制；中国主张主权。", "中", 0.84),
    ("F-HUAYANG", "华阳礁", "Cuarteron Reef", "reef", 8.87, 112.83, ["CHN", "VNM", "TWN"], "CHN", "1988", "artificial",
     "人工岛、灯塔、港池（公开报道）", "中国实际控制；越南主张主权。", "中", 0.91),
    ("F-CHIGUA", "赤瓜礁", "Johnson South Reef", "reef", 9.72, 114.28, ["CHN", "VNM"], "CHN", "1988", "artificial",
     "人工岛、灯塔、驻守设施（公开报道）", "中国实际控制；越南主张主权。", "中", 0.92),
    ("F-DONGMEN", "东门礁", "Hughes Reef", "reef", 9.92, 114.50, ["CHN", "VNM", "PHL"], "CHN", "1988", "artificial",
     "人工岛、灯塔、港池（公开报道）", "中国实际控制；越南、菲律宾主张权利。", "中", 0.9),
    ("F-NANXUN", "南薰礁", "Gaven Reefs", "reef", 10.12, 114.22, ["CHN", "VNM", "PHL", "TWN"], "CHN", "1988", "artificial",
     "人工岛、灯塔、驻守设施（公开报道）", "中国实际控制；越南、菲律宾主张权利。", "中", 0.9),
    ("F-HONGXIU", "鸿庥岛", "Namyit Island", "island", 10.18, 114.36, ["CHN", "VNM", "PHL", "TWN"], "VNM", "1975", "island_full",
     "码头、驻守设施、灯塔（公开资料）", "越南实际控制；中国、菲律宾、台湾地区主张权利。", "中", 0.9),
    ("F-JINGHONG", "景宏岛", "Sin Cowe Island", "island", 9.88, 114.33, ["CHN", "VNM", "PHL", "TWN"], "VNM", "1974", "island_full",
     "码头、驻守设施（公开资料）", "越南实际控制；中国、菲律宾、台湾地区主张权利。", "中", 0.9),
    ("F-DUNQIAN", "敦谦沙洲", "Sand Cay", "cay", 10.37, 114.47, ["CHN", "VNM", "PHL", "TWN"], "VNM", "1974", "low_tide",
     "驻守设施、码头（公开资料）", "越南实际控制；中国、菲律宾、台湾地区主张权利。", "中", 0.88),
    ("F-NANYAO", "南钥岛", "Loaita Island", "island", 10.67, 114.42, ["CHN", "PHL", "TWN", "VNM"], "PHL", "1968", "island_full",
     "驻守设施、渔村（公开资料）", "菲律宾实际控制；中国、越南、台湾地区主张权利。", "中", 0.9),
    ("F-XIYUE", "西月岛", "West York Island", "island", 11.08, 115.02, ["CHN", "PHL", "TWN", "VNM"], "PHL", "1963", "island_full",
     "驻守设施、灯塔（公开资料）", "菲律宾实际控制；中国、越南、台湾地区主张权利。", "中", 0.89),
    ("F-MAHUAN", "马欢岛", "Nanshan Island", "island", 10.73, 115.80, ["CHN", "PHL"], "PHL", "1968", "island_full",
     "驻守设施、渔村（公开资料）", "菲律宾实际控制；中国主张主权。", "中", 0.9),
    ("F-FEIXIN", "费信岛", "Flat Island", "island", 10.82, 115.82, ["CHN", "PHL"], "PHL", "1970", "island_full",
     "驻守设施（公开资料）", "菲律宾实际控制；中国主张主权。", "中", 0.89),
    ("F-BEIZI", "北子岛", "Northeast Cay", "island", 11.45, 114.36, ["CHN", "PHL", "TWN", "VNM"], "PHL", "1971", "island_full",
     "驻守设施、渔民聚居点（公开资料）", "菲律宾实际控制；中国、越南、台湾地区主张权利。", "中", 0.9),
    ("F-NANZI", "南子岛", "Southwest Cay", "island", 11.43, 114.33, ["CHN", "PHL", "TWN", "VNM"], "VNM", "1975", "island_full",
     "码头、驻守设施、灯塔（公开资料）", "越南实际控制；中国、菲律宾、台湾地区主张权利。", "中", 0.9),
    ("F-ZHONGJIAN", "中建岛", "Triton Island", "island", 15.78, 111.20, ["CHN", "VNM", "TWN"], "CHN", "1974", "island_full",
     "驻守设施、灯塔、码头（公开资料）", "中国实际控制；越南主张主权。", "中", 0.93),
    ("F-SHANHU", "珊瑚岛", "Coral Island", "island", 16.53, 111.61, ["CHN", "VNM", "TWN"], "CHN", "1974", "island_full",
     "驻守设施、码头（公开资料）", "中国实际控制；越南主张主权。", "中", 0.92),
    ("F-GANQUAN", "甘泉岛", "Robert Island", "island", 16.50, 111.58, ["CHN", "VNM", "TWN"], "CHN", "1974", "island_full",
     "驻守设施、淡水井（公开资料）", "中国实际控制；越南主张主权。", "低", 0.92),
    ("F-JINYIN", "金银岛", "Money Island", "island", 16.45, 111.51, ["CHN", "VNM", "TWN"], "CHN", "1974", "island_full",
     "驻守设施（公开资料）", "中国实际控制；越南主张主权。", "低", 0.91),
    ("F-CHENHANG", "琛航岛", "Duncan Island", "island", 16.45, 111.70, ["CHN", "VNM", "TWN"], "CHN", "1974", "island_full",
     "码头、驻守设施、纪念碑（公开资料）", "中国实际控制；越南主张主权。", "中", 0.92),
    ("F-JINQING", "晋卿岛", "Drummond Island", "island", 16.46, 111.74, ["CHN", "VNM", "TWN"], "CHN", "1974", "island_full",
     "驻守设施、码头（公开资料）", "中国实际控制；越南主张主权。", "低", 0.91),
    ("F-BEIJIAO", "北礁", "North Reef", "reef", 17.05, 111.30, ["CHN", "VNM"], "CHN", "1974", "low_tide",
     "灯塔、巡航值守（公开资料）", "中国实际控制；越南主张主权。", "低", 0.88),
    ("F-LANGHUA", "浪花礁", "Bombay Reef", "reef", 16.05, 112.30, ["CHN", "VNM"], "NONE", "—", "low_tide",
     "无人驻守，航行危险区", "西沙群岛南部礁体，周边航道密集。", "低", 0.84),
    ("F-HUAGUANG", "华光礁", "Discovery Reef", "reef", 16.22, 111.60, ["CHN", "VNM"], "NONE", "—", "low_tide",
     "无人驻守", "西沙群岛南部大型礁体。", "低", 0.84),
    ("F-PANSHI", "盘石屿", "Passu Keah", "reef", 16.05, 111.45, ["CHN", "VNM"], "NONE", "—", "low_tide",
     "无人驻守", "西沙群岛南部礁体。", "低", 0.84),
    ("F-ZHONGSHA", "中沙大环礁", "Macclesfield Bank", "bank", 15.80, 114.30, ["CHN", "TWN", "PHL"], "NONE", "—", "submerged",
     "完全淹没，无常驻设施", "中沙群岛主要水下环礁；周边为重要航道。", "中", 0.86),
    ("F-HAIMA", "海马滩", "Seahorse Shoal", "shoal", 10.90, 117.30, ["CHN", "PHL"], "NONE", "—", "submerged",
     "完全淹没，无常驻设施", "礼乐滩以东水下滩体，勘测活动敏感。", "低", 0.82),
    ("F-BANYUE", "半月礁", "Half Moon Shoal", "reef", 8.87, 116.28, ["CHN", "PHL", "VNM"], "NONE", "—", "low_tide",
     "无人驻守", "南沙东部航道节点，渔船活动频繁。", "低", 0.84),
    ("F-JIANZHANG", "舰长礁", "Royal Captain Shoal", "reef", 9.03, 116.65, ["CHN", "PHL"], "NONE", "—", "low_tide",
     "无人驻守", "南沙东部礁体，靠近菲律宾巴拉望航道。", "低", 0.83),
    ("F-NANTONG", "南通礁", "Louisa Reef", "reef", 6.33, 113.25, ["CHN", "MYS", "BRN"], "NONE", "—", "low_tide",
     "无人驻守", "南沙南部礁体，靠近文莱与马来西亚主张海域。", "中", 0.84),
    ("F-BEIKANG", "北康暗沙", "North Luconia Shoals", "shoal", 5.60, 112.60, ["CHN", "MYS"], "NONE", "—", "submerged",
     "完全淹没，油气区块邻近", "南沙南部水下滩体，马来西亚油气作业区邻近。", "中", 0.82),
    ("F-NANKANG", "南康暗沙", "South Luconia Shoals", "shoal", 4.80, 112.70, ["CHN", "MYS"], "NONE", "—", "submerged",
     "完全淹没，油气区块邻近", "南沙南部水下滩体。", "低", 0.82),
    ("F-NANHAI", "南海礁", "Mariveles Reef", "reef", 7.98, 113.90, ["CHN", "MYS", "VNM"], "MYS", "1986", "low_tide",
     "马来西亚驻守设施、灯塔（公开资料）", "马来西亚实际控制；中国、越南主张主权。", "中", 0.87),
    ("F-GUANGXING", "光星仔礁", "Ardasier Reef", "reef", 7.60, 113.75, ["CHN", "MYS"], "MYS", "1986", "low_tide",
     "马来西亚驻守设施（公开资料）", "马来西亚实际控制；中国主张主权。", "低", 0.86),
    ("F-BOJI", "簸箕礁", "Erica Reef", "reef", 8.10, 114.15, ["CHN", "MYS"], "MYS", "1986", "low_tide",
     "马来西亚驻守设施（公开资料）", "马来西亚实际控制；中国主张主权。", "低", 0.86),
    ("F-DONGSHA", "东沙岛", "Pratas Island", "island", 20.70, 116.72, ["CHN", "TWN"], "TWN", "1946", "island_full",
     "机场、码头、驻守设施（公开资料）", "台湾地区实际控制；中国大陆主张主权。", "中", 0.9),
]

# Operational sub-regions are analytic overlays, not sovereign boundaries.
SEA_AREAS = [
    ("SA-GULF", "北部湾", "Gulf of Tonkin", "SCS-N01", "中", "#3f9fb5", [[105.0, 17.0], [110.5, 17.0], [110.5, 22.2], [105.5, 22.2]],
     "中越北部湾划界与渔业合作重点海域；走私、越界捕捞与航行冲突风险并存。", ["F-ZHONGJIAN", "F-SHANHU"]),
    ("SA-XISHA", "西沙海域", "Paracel Islands", "SCS-N02", "高", "#47b7b0", [[110.0, 15.0], [113.6, 15.0], [113.6, 17.6], [110.0, 17.6]],
     "西沙群岛及周边航道；主权与渔业纠纷敏感，台风季海况复杂。", ["F-YONGXING", "F-CHENHANG", "F-BEIJIAO"]),
    ("SA-ZHONGSHA", "中沙海域", "Macclesfield Bank", "SCS-N03", "中", "#4aa3c7", [[113.6, 13.0], [116.6, 13.0], [116.6, 17.2], [113.6, 17.2]],
     "中沙大环礁与黄岩岛以西海域；水下滩体多，商船与渔船交通流密集。", ["F-ZHONGSHA", "F-HUANGYAN"]),
    ("SA-NS-N", "南沙北部海域", "North Spratlys", "SCS-N04", "高", "#e0a052", [[111.0, 9.5], [116.8, 9.5], [116.8, 12.8], [111.0, 12.8]],
     "南沙岛礁最密集区域；多国驻守点、补给航线与渔业活动高度交织。", ["F-TAIPING", "F-ZHONGYE", "F-TIEXIAN", "F-NANXUN"]),
    ("SA-NS-C", "南沙中部海域", "Central Spratlys", "SCS-N05", "高", "#e07a58", [[111.0, 7.5], [116.8, 7.5], [116.8, 9.5], [111.0, 9.5]],
     "仁爱礁、仙宾礁、信义礁等热点集中；补给与执法对峙频发。", ["F-RENAI", "F-XIANBIN", "F-XINYI", "F-BISHENG"]),
    ("SA-NS-S", "南沙南部海域", "South Spratlys", "SCS-N06", "中", "#c78b52", [[110.5, 3.0], [116.8, 3.0], [116.8, 7.5], [110.5, 7.5]],
     "南沙南部礁体与油气区块；马来西亚、文莱、越南主张重叠。", ["F-DANWAN", "F-NANTONG", "F-NANHAI"]),
    ("SA-HUANGYAN", "黄岩岛海域", "Scarborough Shoal", "SCS-N07", "高", "#e05555", [[116.6, 13.5], [119.8, 13.5], [119.8, 16.8], [116.6, 16.8]],
     "黄岩岛及周边传统渔场；渔业、护渔与舆论高度敏感。", ["F-HUANGYAN"]),
    ("SA-LILE", "礼乐滩—东北海域", "Reed Bank / NE Spratlys", "SCS-N08", "中", "#b78be0", [[116.0, 9.5], [119.0, 9.5], [119.0, 12.8], [116.0, 12.8]],
     "礼乐滩油气勘探与地震调查活动集中；菲律宾巴拉望以西。", ["F-LILE", "F-HAIMA"]),
    ("SA-ZENGMI", "曾母暗沙—南康海域", "James Shoal / Luconia", "SCS-N09", "中", "#7fae72", [[109.5, 2.5], [114.0, 2.5], [114.0, 5.8], [109.5, 5.8]],
     "中国最南端主张区域与马来西亚大陆架主张重叠；渔业与油气活动并存。", ["F-ZENGMI", "F-BEIKANG", "F-NANKANG"]),
    ("SA-WANAN", "万安滩海域", "Vanguard Bank", "SCS-N10", "高", "#d18b45", [[108.0, 6.0], [111.2, 6.0], [111.2, 9.5], [108.0, 9.5]],
     "中越油气勘探对峙高发区；钻井平台与补给船活动需重点监测。", ["F-WANAN"]),
    ("SA-NATUNA", "北纳土纳海域", "North Natuna Sea", "SCS-N11", "中", "#5b9bd5", [[104.0, -3.0], [110.0, -3.0], [110.0, 6.0], [104.0, 6.0]],
     "印度尼西亚纳土纳群岛专属经济区；渔业与能源活动密集。", []),
]


def entitlement_fields(kind: str) -> tuple[str, str]:
    if kind == "island_full":
        return "岛屿（可主张12/24/200海里）", "UNCLOS第121条：岛屿可拥有领海、毗连区和专属经济区。"
    if kind == "rock_12_24":
        return "岩礁（可主张12/24海里）", "UNCLOS第121条第3款：不能维持人类居住或其本身经济生活的岩礁，不应有专属经济区或大陆架。"
    if kind == "low_tide":
        return "低潮高地（不当然产生领海）", "UNCLOS第13条：低潮高地是否可作为领海基线取决于其位置；人工设施不改变法律属性。"
    if kind == "submerged":
        return "水下滩体（不产生领土权利）", "完全淹没的滩体不构成岛屿；相关权利取决于大陆架与专属经济区划界。"
    if kind == "artificial":
        return "人工岛/设施（不产生海洋权利）", "UNCLOS第60、80条：人工岛屿、设施和结构不具有岛屿地位，不产生领海，不影响划界。"
    return "法律属性存在争议", "各方对岛礁法律属性与海洋权利范围立场不同。"


def build_features():
    rows = []
    for (fid, zh, en, ftype, lat, lon, claimants, controller, since, ent, facilities, note, value, conf) in FEATURES:
        label, basis = entitlement_fields(ent)
        rows.append({
            "id": fid, "name_zh": zh, "name_en": en, "type": ftype,
            "lat": lat, "lon": lon, "claimants": claimants, "controller": controller,
            "control_since": since, "entitlement": ent, "entitlement_label": label,
            "entitlement_basis": basis, "facilities": facilities, "note": note,
            "strategic_value": value, "confidence": conf,
            "source_ids": ["S-NE", "S-UNCLOS", "S-GAZETTEER"],
            "disputed": len(claimants) > 1,
            "synthetic": False,
        })
    return rows


def main():
    countries = COUNTRIES
    features = build_features()
    sea_areas = [
        {"id": a[0], "name": a[1], "name_en": a[2], "code": a[3], "risk": a[4],
         "color": a[5], "polygon": a[6], "description": a[7], "feature_ids": a[8],
         "type": "analytic_subregion", "synthetic": False}
        for a in SEA_AREAS
    ]
    (OUT / "countries.json").write_text(json.dumps(countries, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "features.json").write_text(json.dumps(features, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "sea_areas.json").write_text(json.dumps(sea_areas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"countries={len(countries)} features={len(features)} sea_areas={len(sea_areas)}")


if __name__ == "__main__":
    main()
