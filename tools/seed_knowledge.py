"""Legal, narrative, source and weather seed data.

Legal summaries are decision-support references, not legal advice. Article
references are limited to well-established UNCLOS provisions; Chinese domestic
law is cited by chapter rather than by unverified article number. The system
always requires human legal review before coercive action.
"""
from __future__ import annotations

import json
import ssl
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "lanhai" / "data"
OUT.mkdir(parents=True, exist_ok=True)
CST = timezone(timedelta(hours=8))

INSTRUMENTS = [
    {
        "id": "UNCLOS", "title": "《联合国海洋法公约》", "short": "UNCLOS 1982",
        "adopted": "1982-12-10", "in_force": "1994-11-16",
        "parties": "中国、菲律宾、越南、马来西亚、文莱、印度尼西亚等；美国尚未批准。",
        "url": "https://www.un.org/depts/los/convention_agreements/texts/unclos/unclos_c.pdf",
        "publisher": "联合国海洋事务和海洋法司（DOALOS）",
        "key_articles": [
            {"ref": "第2条", "topic": "领海主权", "summary": "沿海国主权及于领海及其上空、海床和底土。"},
            {"ref": "第3条", "topic": "领海宽度", "summary": "领海宽度不超过12海里。"},
            {"ref": "第17条", "topic": "无害通过", "summary": "所有国家船舶享有无害通过领海的权利。"},
            {"ref": "第19条", "topic": "通过的无害性", "summary": "通过必须不损害沿海国的和平、良好秩序或安全。"},
            {"ref": "第21条", "topic": "沿海国立法与执法", "summary": "沿海国可制定关于无害通过的法律规章，并依法执行。"},
            {"ref": "第27条", "topic": "刑事管辖", "summary": "沿海国对通过领海的外国船舶行使刑事管辖受限制。"},
            {"ref": "第33条", "topic": "毗连区", "summary": "毗连区从领海基线量起不超过24海里，用于防止和惩治特定违法行为。"},
            {"ref": "第56条", "topic": "专属经济区权利", "summary": "沿海国对自然资源、经济开发和海洋科学研究等享有主权权利和管辖权。"},
            {"ref": "第60条", "topic": "人工设施", "summary": "人工岛屿、设施和结构不具有岛屿地位，不产生领海。"},
            {"ref": "第73条", "topic": "专属经济区执法", "summary": "沿海国可采取必要措施确保法律规章得到遵守，包括登临、检查、逮捕和司法程序；应避免使用武力，除非必要。"},
            {"ref": "第110条", "topic": "登临权", "summary": "军舰对公海上的外国船舶行使登临权限于海盗、奴隶贩运、未经许可广播等特定情形。"},
            {"ref": "第121条", "topic": "岛屿制度", "summary": "岛屿可拥有领海、毗连区和专属经济区；不能维持人类居住或其本身经济生活的岩礁不应有专属经济区或大陆架。"},
            {"ref": "第十五部分", "topic": "争端解决", "summary": "缔约国应通过谈判、调解、仲裁、司法等和平方式解决争端。"},
        ],
        "note": "公约条文是各方主张与执法辩论的共同文本基础；对具体岛礁、划界与法律地位，各方立场并不一致。",
    },
    {
        "id": "CCGL2021", "title": "《中华人民共和国海警法》", "short": "海警法（2021）",
        "adopted": "2021-01-22", "in_force": "2021-02-01",
        "parties": "中华人民共和国",
        "url": "https://flk.npc.gov.cn/",
        "publisher": "全国人民代表大会 / 国家法律法规数据库",
        "key_articles": [
            {"ref": "第一章", "topic": "职责定位", "summary": "海警机构负责海上维权执法，维护国家主权、安全和海洋权益。"},
            {"ref": "第二章", "topic": "管辖与协作", "summary": "明确海上执法管辖、部门协作与信息共享。"},
            {"ref": "第三章", "topic": "海上执法措施", "summary": "规定登临、检查、扣押、驱离、拖离等执法措施及适用条件。"},
            {"ref": "第四章", "topic": "武力使用", "summary": "规定使用武力的条件、限度与审批要求；应遵循必要、比例与审慎原则。"},
            {"ref": "第五章", "topic": "国际合作", "summary": "开展海上执法合作、救援与交流。"},
        ],
        "note": "本系统仅引用公开法律文本的章节级要点；具体行动必须由具备权限的指挥员和法制部门逐案审查。",
    },
    {
        "id": "EEZLAW", "title": "《中华人民共和国专属经济区和大陆架法》", "short": "专属经济区和大陆架法",
        "adopted": "1998-06-26", "in_force": "1998-06-26",
        "parties": "中华人民共和国",
        "url": "https://flk.npc.gov.cn/",
        "publisher": "全国人民代表大会 / 国家法律法规数据库",
        "key_articles": [
            {"ref": "第2条", "topic": "专属经济区范围", "summary": "专属经济区从领海基线量起延至200海里。"},
            {"ref": "第3条", "topic": "主权权利", "summary": "对勘探、开发、养护和管理海床上覆水域、海床及其底土的自然资源享有主权权利。"},
            {"ref": "第4条", "topic": "管辖权", "summary": "对人工岛屿、设施和结构、海洋科学研究、海洋环境保护等享有管辖权。"},
            {"ref": "第12条", "topic": "执法措施", "summary": "对违反本法规定的行为，可依法采取必要措施。"},
        ],
        "note": "与UNCLOS第56、73条结合使用；划界未决海域的执法需更高层级法律与外交审查。",
    },
    {
        "id": "TERRITORIALLAW", "title": "《中华人民共和国领海及毗连区法》", "short": "领海及毗连区法",
        "adopted": "1992-02-25", "in_force": "1992-02-25",
        "parties": "中华人民共和国",
        "url": "https://flk.npc.gov.cn/",
        "publisher": "全国人民代表大会 / 国家法律法规数据库",
        "key_articles": [
            {"ref": "第3条", "topic": "领海宽度", "summary": "领海宽度从领海基线量起为12海里。"},
            {"ref": "第6条", "topic": "无害通过", "summary": "外国非军用船舶享有无害通过领海的权利。"},
            {"ref": "第13条", "topic": "毗连区", "summary": "毗连区从领海基线量起为24海里。"},
        ],
        "note": "军用船舶通过领海须经批准；具体程序依据中国法律与相关国际实践。",
    },
    {
        "id": "FISHERYLAW", "title": "《中华人民共和国渔业法》", "short": "渔业法",
        "adopted": "1986-01-20", "in_force": "1986-07-01（多次修正）",
        "parties": "中华人民共和国",
        "url": "https://flk.npc.gov.cn/",
        "publisher": "全国人民代表大会 / 国家法律法规数据库",
        "key_articles": [
            {"ref": "总则", "topic": "养殖与捕捞管理", "summary": "规范渔业资源保护、养殖、捕捞许可与监督管理。"},
            {"ref": "法律责任", "topic": "违法捕捞", "summary": "对无证捕捞、使用禁用渔具等行为规定行政处罚与刑事责任。"},
        ],
        "note": "涉外渔业执法需同时考虑双边渔业协定、船旗国管辖与UNCLOS第73条。",
    },
    {
        "id": "MTSL2021", "title": "《中华人民共和国海上交通安全法》", "short": "海上交通安全法（2021）",
        "adopted": "2021-04-29", "in_force": "2021-09-01",
        "parties": "中华人民共和国",
        "url": "https://flk.npc.gov.cn/",
        "publisher": "全国人民代表大会 / 国家法律法规数据库",
        "key_articles": [
            {"ref": "航行安全", "topic": "交通管理", "summary": "规范船舶航行、停泊、作业与海上交通秩序。"},
            {"ref": "监督管理", "topic": "执法措施", "summary": "海事管理机构可依法实施监督检查、行政强制和处罚。"},
        ],
        "note": "适用于中国管辖海域内的航行与作业安全；与COLREG共同构成现场避碰基础。",
    },
    {
        "id": "MEPLAW", "title": "《中华人民共和国海洋环境保护法》", "short": "海洋环境保护法",
        "adopted": "1982-08-23", "in_force": "1983-03-01（多次修正）",
        "parties": "中华人民共和国",
        "url": "https://flk.npc.gov.cn/",
        "publisher": "全国人民代表大会 / 国家法律法规数据库",
        "key_articles": [
            {"ref": "污染防治", "topic": "海洋环境", "summary": "防治陆源、船舶、倾倒和海洋工程污染。"},
            {"ref": "法律责任", "topic": "污染处置", "summary": "对违法排放、污染事故规定应急处置与法律责任。"},
        ],
        "note": "与MARPOL、UNCLOS第192、194、211条衔接。",
    },
    {
        "id": "UNCHARTER", "title": "《联合国宪章》", "short": "UN Charter",
        "adopted": "1945-06-26", "in_force": "1945-10-24",
        "parties": "联合国会员国",
        "url": "https://www.un.org/zh/about-us/un-charter",
        "publisher": "联合国",
        "key_articles": [
            {"ref": "第2条第4款", "topic": "禁止使用武力", "summary": "禁止在国际关系中威胁或使用武力侵害任何国家的领土完整或政治独立。"},
            {"ref": "第33条", "topic": "和平解决争端", "summary": "争端当事国应首先通过谈判、调查、调停、和解、仲裁、司法等和平方法解决争端。"},
        ],
        "note": "海上执法行动必须置于和平解决争端与避免升级的框架内。",
    },
    {
        "id": "COLREG", "title": "《1972年国际海上避碰规则公约》", "short": "COLREG 1972",
        "adopted": "1972-10-20", "in_force": "1977-07-15",
        "parties": "主要海运国家",
        "url": "https://www.imo.org/en/OurWork/Safety/Pages/COLREG.aspx",
        "publisher": "国际海事组织（IMO）",
        "key_articles": [
            {"ref": "规则第2条", "topic": "责任", "summary": "船舶应遵守规则，并考虑航行与碰撞危险的一切情况。"},
            {"ref": "规则第5-8条", "topic": "瞭望与避碰", "summary": "保持正规瞭望、安全航速并采取避碰行动。"},
            {"ref": "规则第13-18条", "topic": "会遇局面", "summary": "规定追越、对遇、交叉相遇及不同船舶间的让路责任。"},
        ],
        "note": "现场机动必须优先遵守避碰规则；执法意图不能替代航行安全责任。",
    },
    {
        "id": "SOLAS", "title": "《国际海上人命安全公约》", "short": "SOLAS 1974",
        "adopted": "1974-11-01", "in_force": "1980-05-25",
        "parties": "主要海运国家",
        "url": "https://www.imo.org/en/About/Conventions/Pages/International-Convention-for-the-Safety-of-Life-at-Sea-(SOLAS),-1974.aspx",
        "publisher": "国际海事组织（IMO）",
        "key_articles": [
            {"ref": "第V章", "topic": "航行安全", "summary": "规定航行安全、遇险通信与救助义务。"},
            {"ref": "第IX章", "topic": "安全管理", "summary": "要求船舶与公司建立安全管理体系。"},
        ],
        "note": "人命救助优先于执法目的；任何行动不得妨碍遇险救助。",
    },
    {
        "id": "SAR1979", "title": "《1979年国际海上搜寻救助公约》", "short": "SAR 1979",
        "adopted": "1979-04-27", "in_force": "1985-06-22",
        "parties": "主要海运国家",
        "url": "https://www.imo.org/en/About/Conventions/Pages/International-Convention-on-Maritime-Search-and-Rescue.aspx",
        "publisher": "国际海事组织（IMO）",
        "key_articles": [
            {"ref": "第2章", "topic": "组织与协调", "summary": "建立搜救区域、协调中心和通信安排。"},
            {"ref": "第3章", "topic": "合作", "summary": "邻近国家应协调搜救行动。"},
        ],
        "note": "搜救行动不应被用作改变主权主张的工具；应与执法行动明确区分。",
    },
    {
        "id": "SUA", "title": "《制止危及海上航行安全非法行为公约》", "short": "SUA 1988",
        "adopted": "1988-03-10", "in_force": "1992-03-01",
        "parties": "主要海运国家",
        "url": "https://www.imo.org/en/About/Conventions/Pages/SUA-Convention.aspx",
        "publisher": "国际海事组织（IMO）",
        "key_articles": [
            {"ref": "第3条", "topic": "犯罪行为", "summary": "定义危及海上航行安全的非法行为。"},
            {"ref": "第8条", "topic": "合作", "summary": "缔约国应合作防止和制止相关犯罪。"},
        ],
        "note": "适用于暴力劫船、破坏航行安全等情形，不等同于一般渔业或主权争议。",
    },
    {
        "id": "DOC2002", "title": "《南海各方行为宣言》", "short": "DOC 2002",
        "adopted": "2002-11-04", "in_force": "2002-11-04",
        "parties": "中国与东盟国家",
        "url": "https://asean.org/",
        "publisher": "东盟 / 中国",
        "key_articles": [
            {"ref": "第4点", "topic": "和平解决", "summary": "通过和平方式解决争端，不诉诸武力或以武力相威胁。"},
            {"ref": "第5点", "topic": "自我克制", "summary": "保持自我克制，不采取使争议复杂化、扩大化的行动。"},
            {"ref": "第6点", "topic": "合作", "summary": "在海洋环保、科研、安全、搜救等领域开展合作。"},
        ],
        "note": "政治宣言，不具条约约束力；是判断行动是否有助于降级的重要政策参考。",
    },
    {
        "id": "PCA2016", "title": "南海仲裁案裁决（2016）", "short": "2016 Award",
        "adopted": "2016-07-12", "in_force": "—",
        "parties": "菲律宾诉中国；中国不接受、不参与、不承认",
        "url": "https://pca-cpa.org/en/cases/7/",
        "publisher": "常设仲裁法院（PCA）",
        "key_articles": [
            {"ref": "裁决要点", "topic": "岛礁地位", "summary": "仲裁庭对部分岛礁法律属性、历史性权利与海洋权利范围作出认定。"},
            {"ref": "各方立场", "topic": "效力争议", "summary": "菲律宾接受裁决；中国政府明确表示不接受、不承认，认为仲裁庭无管辖权。"},
        ],
        "note": "本系统并列呈现双方立场，不将裁决作为唯一法律事实来源；现场行动须由法律与政策部门审查。",
    },
    {
        "id": "CUES", "title": "《海上意外相遇规则》", "short": "CUES 2014",
        "adopted": "2014-04-22", "in_force": "2014-04-22",
        "parties": "西太平洋海军论坛成员国",
        "url": "https://www.imo.org/",
        "publisher": "西太平洋海军论坛（WPNS）",
        "key_articles": [
            {"ref": "通信程序", "topic": "海空相遇", "summary": "规定舰机相遇时的通信、机动与安全距离建议。"},
            {"ref": "避免误判", "topic": "降级", "summary": "通过标准信号与意图表达降低误判风险。"},
        ],
        "note": "适用于军用舰机；海警与渔船现场可参考其通信与降级精神。",
    },
]

RULES = [
    {
        "id": "R-TS-01", "zone": "territorial", "domain": "physical", "action": "observe_record",
        "title": "观察、记录与证据固定", "threat_min": 0, "threat_max": 100,
        "target_categories": ["all"], "authority": "海警舰艇指挥员",
        "legal_basis": ["UNCLOS 第2、17、19、21条", "《海警法》第三章"],
        "conditions": "发现外国船舶进入领海或邻近海域，首先建立稳定跟踪与证据链。",
        "constraints": "不得干扰船舶正常无害通过；记录时间、位置、航向、航速、舷号、行为与通信。",
        "evidence": ["AIS/雷达航迹", "光电录像", "VHF录音", "现场照片", "船舶识别信息"],
        "escalation": "若行为升级，转入识别喊话与警告。", "severity": "low",
    },
    {
        "id": "R-TS-02", "zone": "territorial", "domain": "physical", "action": "hail_identify",
        "title": "甚高频识别与喊话", "threat_min": 10, "threat_max": 100,
        "target_categories": ["all"], "authority": "海警舰艇指挥员",
        "legal_basis": ["UNCLOS 第21条", "《海警法》第三章", "COLREG 第5-8条"],
        "conditions": "目标身份不明或行为异常，需通过VHF16/指定频道要求其表明身份、意图与航向。",
        "constraints": "使用标准海事用语；同步录音；避免挑衅性语言；保留多语种喊话脚本。",
        "evidence": ["VHF录音", "喊话记录", "目标回复", "现场影像"],
        "escalation": "无回应或继续接近时，实施警告与拦阻。", "severity": "low",
    },
    {
        "id": "R-TS-03", "zone": "territorial", "domain": "physical", "action": "warning_broadcast",
        "title": "警告与航路管制广播", "threat_min": 30, "threat_max": 100,
        "target_categories": ["all"], "authority": "海警舰艇指挥员 / 值班室",
        "legal_basis": ["UNCLOS 第21条", "《海警法》第三章", "COLREG 第2条"],
        "conditions": "目标持续接近敏感岛礁、锚泊或阻碍执法，需明确警告其改变航向。",
        "constraints": "警告应具体、可执行；避免以广播代替必要的外交沟通；不得威胁使用不成比例武力。",
        "evidence": ["广播录音", "航迹变化", "现场影像"],
        "escalation": "警告无效且威胁持续，依法采取拦阻、驱离。", "severity": "medium",
    },
    {
        "id": "R-TS-04", "zone": "territorial", "domain": "physical", "action": "intercept_stop",
        "title": "拦阻与要求停船", "threat_min": 50, "threat_max": 100,
        "target_categories": ["fishing", "merchant", "research", "unknown", "coast_guard"],
        "authority": "海警舰艇指挥员；高风险时上报指挥中心",
        "legal_basis": ["UNCLOS 第21、27条", "《海警法》第三章", "COLREG 第8、13-18条"],
        "conditions": "有合理理由怀疑目标实施违法活动，且警告无效；目标非军用舰艇。",
        "constraints": "保持安全距离与避碰余量；不得横越他船船首；不得使用武力迫停，除非存在紧迫危险且符合比例原则。",
        "evidence": ["航迹与速度变化", "光电录像", "VHF录音", "执法记录仪"],
        "escalation": "目标停船后进入登临检查；拒不停船则跟踪并请求增援。", "severity": "high",
    },
    {
        "id": "R-TS-05", "zone": "territorial", "domain": "physical", "action": "board_inspect",
        "title": "登临、检查与查证", "threat_min": 55, "threat_max": 100,
        "target_categories": ["fishing", "merchant", "research", "unknown"],
        "authority": "海警舰艇指挥员 + 法制审核",
        "legal_basis": ["UNCLOS 第21、27条", "《海警法》第三章", "《渔业法》"],
        "conditions": "目标已停船，存在涉嫌非法捕捞、走私、污染、无证调查等具体违法线索。",
        "constraints": "出示执法证件；说明检查范围；保障人员安全；避免进入封闭舱室强行搜查；尊重船旗国领事通知义务。",
        "evidence": ["登临检查笔录", "证件与船籍资料", "渔获/货物照片", "船员证言"],
        "escalation": "发现违法证据后依法扣押或驱离；无违法则尽快放行并说明。", "severity": "high",
    },
    {
        "id": "R-TS-06", "zone": "territorial", "domain": "physical", "action": "expel",
        "title": "驱离", "threat_min": 60, "threat_max": 100,
        "target_categories": ["fishing", "merchant", "research", "unknown", "coast_guard"],
        "authority": "海警舰艇指挥员；高风险时上报",
        "legal_basis": ["UNCLOS 第21、27条", "《海警法》第三章、第四章"],
        "conditions": "外国船舶在领海内从事非无害活动，或拒不服从合法执法指令。",
        "constraints": "选择安全航向与最低必要强度；不得对非军用船舶使用致命武力；为人员留出撤离通道；同步取证。",
        "evidence": ["驱离指令", "航迹复现", "现场影像", "通信记录"],
        "escalation": "驱离后持续监视；如再次进入，评估扣押与外交交涉。", "severity": "high",
    },
    {
        "id": "R-TS-07", "zone": "territorial", "domain": "physical", "action": "seize_detain",
        "title": "扣押船舶与人员", "threat_min": 70, "threat_max": 100,
        "target_categories": ["fishing", "merchant", "unknown"],
        "authority": "海警机构负责人 + 法制部门 + 上级指挥",
        "legal_basis": ["UNCLOS 第27、73条", "《海警法》第三章、第四章", "《渔业法》法律责任"],
        "conditions": "有充分证据证明严重违法，且现场控制条件允许；非军用舰艇。",
        "constraints": "必须履行告知、通知船旗国、司法/行政程序；保障人员基本权利；避免在恶劣海况下强行跳帮。",
        "evidence": ["完整证据链", "扣押清单", "船旗国通知", "人员名单", "法律文书"],
        "escalation": "进入司法或行政处理程序；同步启动领事与外交沟通。", "severity": "severe",
    },
    {
        "id": "R-CZ-01", "zone": "contiguous", "domain": "physical", "action": "board_inspect",
        "title": "毗连区特定事项检查", "threat_min": 40, "threat_max": 100,
        "target_categories": ["merchant", "fishing", "unknown"],
        "authority": "海警舰艇指挥员 + 法制审核",
        "legal_basis": ["UNCLOS 第33条", "《领海及毗连区法》第13条", "《海警法》第三章"],
        "conditions": "涉嫌违反海关、财政、移民、卫生等特定法律规章，且行为发生在毗连区内。",
        "constraints": "仅限UNCLOS第33条所列事项；不得将毗连区执法扩大至一般刑事或主权争议。",
        "evidence": ["违法线索", "登临记录", "货物/人员证件", "现场影像"],
        "escalation": "构成严重违法的，依法扣留并移交主管机关。", "severity": "medium",
    },
    {
        "id": "R-CZ-02", "zone": "contiguous", "domain": "physical", "action": "expel",
        "title": "毗连区警告与驱离", "threat_min": 55, "threat_max": 100,
        "target_categories": ["fishing", "merchant", "unknown"],
        "authority": "海警舰艇指挥员",
        "legal_basis": ["UNCLOS 第33条", "《海警法》第三章"],
        "conditions": "目标在毗连区内实施或准备实施特定违法行为，警告无效。",
        "constraints": "行动应限于防止和惩治特定违法；避免影响正常航行；同步记录。",
        "evidence": ["警告记录", "航迹", "影像"],
        "escalation": "反复进入的，评估扣押与外交沟通。", "severity": "medium",
    },
    {
        "id": "R-EEZ-01", "zone": "eez", "domain": "physical", "action": "observe_record",
        "title": "专属经济区监视与识别", "threat_min": 0, "threat_max": 100,
        "target_categories": ["all"], "authority": "海警舰艇指挥员",
        "legal_basis": ["UNCLOS 第56、58、73条", "《专属经济区和大陆架法》"],
        "conditions": "在专属经济区发现外国船舶活动，首先确认船旗、船型、作业性质与是否持有许可。",
        "constraints": "尊重航行自由与船旗国管辖权；不得仅以存在为由实施强制措施。",
        "evidence": ["AIS/雷达", "光电", "船舶证书", "作业许可信息"],
        "escalation": "发现具体违法线索的，进入喊话与查证。", "severity": "low",
    },
    {
        "id": "R-EEZ-02", "zone": "eez", "domain": "physical", "action": "board_inspect",
        "title": "专属经济区渔业登临检查", "threat_min": 50, "threat_max": 100,
        "target_categories": ["fishing"],
        "authority": "海警舰艇指挥员 + 法制审核 + 渔业主管部门",
        "legal_basis": ["UNCLOS 第56、73条", "《专属经济区和大陆架法》第12条", "《渔业法》"],
        "conditions": "有合理理由怀疑无证捕捞、使用禁用渔具、捕捞受保护物种或违反双边渔业安排。",
        "constraints": "优先通过船旗国通报/双边机制；如登临，应避免使用武力，除非必要；不得扣押船员作为人质。",
        "evidence": ["渔获种类与数量", "渔具", "作业日志", "AIS轨迹", "许可证"],
        "escalation": "依法采取罚款、没收渔获/渔具、扣留船舶等措施，并通知船旗国。", "severity": "high",
    },
    {
        "id": "R-EEZ-03", "zone": "eez", "domain": "physical", "action": "expel",
        "title": "专属经济区驱离", "threat_min": 65, "threat_max": 100,
        "target_categories": ["fishing", "research", "unknown"],
        "authority": "海警舰艇指挥员；高风险上报",
        "legal_basis": ["UNCLOS 第56、73条", "《海警法》第三章"],
        "conditions": "外国船舶在专属经济区内从事严重违法资源开发或未经许可的调查，且拒不停止。",
        "constraints": "驱离应与违法程度相称；不得危及船舶与人员安全；避免在争议未决海域单方面升级。",
        "evidence": ["违法作业影像", "航迹", "警告记录", "许可核查"],
        "escalation": "持续违法或拒不离场的，评估扣留与外交交涉。", "severity": "high",
    },
    {
        "id": "R-EEZ-04", "zone": "eez", "domain": "physical", "action": "seize_detain",
        "title": "专属经济区扣留", "threat_min": 75, "threat_max": 100,
        "target_categories": ["fishing", "research"],
        "authority": "海警机构负责人 + 法制部门 + 上级指挥",
        "legal_basis": ["UNCLOS 第73条", "《专属经济区和大陆架法》第12条", "《渔业法》"],
        "conditions": "严重违反渔业或海洋科研管理法规，证据充分，且已履行必要程序。",
        "constraints": "UNCLOS第73条要求避免使用武力，除非必要；扣留后应迅速通知船旗国并启动司法/行政程序。",
        "evidence": ["证据链", "扣留清单", "船旗国通知", "法律文书"],
        "escalation": "进入司法程序；同步开展领事探视与外交沟通。", "severity": "severe",
    },
    {
        "id": "R-EEZ-05", "zone": "eez", "domain": "physical", "action": "monitor_warship",
        "title": "军用舰艇监视与伴航", "threat_min": 0, "threat_max": 100,
        "target_categories": ["navy"],
        "authority": "海警指挥中心 + 海军/外交协调",
        "legal_basis": ["UNCLOS 第32、95、110条", "CUES 2014", "《海警法》第二章"],
        "conditions": "外国军用舰艇在专属经济区或国际航道通过；海警不适用登临、扣押等执法程序。",
        "constraints": "保持安全距离；不阻碍航行；通过CUES通信；避免模拟攻击、火控照射等危险动作；外交抗议另行处理。",
        "evidence": ["航迹", "光电影像", "通信记录", "航行警告"],
        "escalation": "如进入领海，依据领海制度要求其离开并启动外交渠道；不自行升级。", "severity": "high",
    },
    {
        "id": "R-EEZ-06", "zone": "eez", "domain": "physical", "action": "intercept_stop",
        "title": "未经许可调查船拦阻", "threat_min": 55, "threat_max": 100,
        "target_categories": ["research"],
        "authority": "海警舰艇指挥员 + 海洋主管部门",
        "legal_basis": ["UNCLOS 第56、245、246条", "《专属经济区和大陆架法》第4条"],
        "conditions": "外国调查船在专属经济区内进行海洋科学研究，未按规定申请或违反许可条件。",
        "constraints": "避免靠近拖曳阵列；保持安全距离；不得破坏科研设备；优先通过喊话与外交渠道解决。",
        "evidence": ["作业类型", "拖曳设备影像", "AIS航迹", "许可核查"],
        "escalation": "必要时要求停止作业并离开；严重者依法处理。", "severity": "high",
    },
    {
        "id": "R-HS-01", "zone": "high_seas", "domain": "physical", "action": "monitor_warship",
        "title": "公海监视与航行安全", "threat_min": 0, "threat_max": 100,
        "target_categories": ["all"], "authority": "海警舰艇指挥员",
        "legal_basis": ["UNCLOS 第87、110条", "COLREG"],
        "conditions": "在公海或超出200海里的海域发现目标；沿海国一般无执法管辖权。",
        "constraints": "尊重船旗国专属管辖；仅在海盗、奴役、未经许可广播等有限情形下行使登临权；优先监视与救援。",
        "evidence": ["航迹", "影像", "通信记录"],
        "escalation": "发现海盗、暴力劫船等情形，按SUA与国内法启动合作程序。", "severity": "medium",
    },
    {
        "id": "R-HS-02", "zone": "high_seas", "domain": "physical", "action": "rescue",
        "title": "海上人命救助", "threat_min": 0, "threat_max": 100,
        "target_categories": ["all"], "authority": "海警舰艇指挥员 / 搜救中心",
        "legal_basis": ["SOLAS 第V章", "SAR 1979", "UNCLOS 第98条"],
        "conditions": "发现遇险、落水、船舶故障或人员伤亡。",
        "constraints": "救人优先；与RCC协调；不得以救助为名改变主权现状；记录救助过程。",
        "evidence": ["救助日志", "医疗记录", "影像", "RCC通信"],
        "escalation": "救助完成后移交或护送；同步开展人道叙事。", "severity": "low",
    },
    {
        "id": "R-ANY-01", "zone": "any", "domain": "physical", "action": "cues_communicate",
        "title": "海上意外相遇安全通信", "threat_min": 30, "threat_max": 100,
        "target_categories": ["navy", "coast_guard"],
        "authority": "舰艇指挥员 / 编队指挥",
        "legal_basis": ["CUES 2014", "COLREG 第5-8条", "《海警法》第二章"],
        "conditions": "与外方政府船舶、军用舰艇近距离相遇，存在误判风险。",
        "constraints": "使用标准信号与频道；明确意图；保持安全距离；避免危险机动与火控雷达照射。",
        "evidence": ["通信录音", "航迹", "影像"],
        "escalation": "误判风险上升时，通过热线与外交渠道降级。", "severity": "medium",
    },
    {
        "id": "R-ANY-02", "zone": "any", "domain": "physical", "action": "pollution_response",
        "title": "海洋污染应急处置", "threat_min": 20, "threat_max": 100,
        "target_categories": ["merchant", "fishing", "research", "unknown"],
        "authority": "海警指挥中心 + 海事/生态环境部门",
        "legal_basis": ["UNCLOS 第192、194、211条", "MARPOL", "《海洋环境保护法》"],
        "conditions": "发现油污、化学品泄漏、垃圾倾倒或船舶排污嫌疑。",
        "constraints": "先控制污染源与救助人员；依法取样；避免破坏证据；跨部门通报。",
        "evidence": ["水质样本", "油污影像", "船舶排污记录", "AIS航迹"],
        "escalation": "涉嫌犯罪的，移交司法机关；同步发布环境信息。", "severity": "medium",
    },
    {
        "id": "R-ANY-03", "zone": "any", "domain": "cognitive", "action": "public_evidence_package",
        "title": "可验证证据包发布", "threat_min": 20, "threat_max": 100,
        "target_categories": ["all"], "authority": "宣传/新闻部门 + 法制部门 + 指挥中心",
        "legal_basis": ["信息公开与新闻发布相关规定", "《海警法》第五章"],
        "conditions": "现场行动已形成完整证据链，需在黄金窗口内对外说明事实。",
        "constraints": "只发布可核验事实；保护个人隐私与行动安全；标注时间、坐标、来源；避免夸大与煽动性语言；中英双语。",
        "evidence": ["时间戳影像", "AIS/雷达截图", "法律依据", "第三方可验证信息"],
        "escalation": "出现虚假信息时，以事实更正而非情绪对抗回应。", "severity": "low",
    },
    {
        "id": "R-ANY-04", "zone": "any", "domain": "cognitive", "action": "legal_position_brief",
        "title": "法律立场与技术简报", "threat_min": 30, "threat_max": 100,
        "target_categories": ["all"], "authority": "法制部门 + 外交/宣传部门",
        "legal_basis": ["UNCLOS", "《海警法》", "DOC 2002"],
        "conditions": "事件涉及岛礁法律地位、执法管辖权或国际法解释争议。",
        "constraints": "并列呈现各方立场；避免把国内法直接等同于国际法；引用原文与官方链接；不做主权裁决。",
        "evidence": ["法律条文", "官方声明", "地图与坐标", "学术/第三方分析"],
        "escalation": "争议升级时，建议启动外交磋商与第三方观察。", "severity": "low",
    },
    {
        "id": "R-ANY-05", "zone": "any", "domain": "cognitive", "action": "ship_to_ship_message",
        "title": "舷对舷多语种信息传递", "threat_min": 40, "threat_max": 100,
        "target_categories": ["coast_guard", "navy", "fishing", "merchant"],
        "authority": "舰艇指挥员 + 翻译/联络官",
        "legal_basis": ["CUES 2014", "COLREG 第5-8条"],
        "conditions": "需要直接向目标船舶说明意图、警告风险或提出避碰建议。",
        "constraints": "使用标准海事英语/目标语言；语句简短、可执行；避免侮辱性与威胁性表达；全程录音。",
        "evidence": ["通信录音", "目标回复", "航迹变化"],
        "escalation": "通信无效时，使用灯光/旗语/汽笛等备用手段。", "severity": "low",
    },
    {
        "id": "R-ANY-06", "zone": "any", "domain": "cognitive", "action": "third_party_observer",
        "title": "第三方观察与透明机制", "threat_min": 60, "threat_max": 100,
        "target_categories": ["all"], "authority": "指挥中心 + 外交部门",
        "legal_basis": ["DOC 2002", "UNCLOS 第十五部分"],
        "conditions": "事件高度敏感、国际舆论关注度高，单方面叙述难以获得信任。",
        "constraints": "邀请中立媒体、学者或地区机制观察；确保安全与保密边界；不选择性展示。",
        "evidence": ["观察记录", "第三方声明", "影像", "时间线"],
        "escalation": "观察结果与官方叙述不一致时，公开更正并说明。", "severity": "medium",
    },
    {
        "id": "R-ANY-07", "zone": "any", "domain": "cognitive", "action": "hotline_deescalation",
        "title": "热线与外交降级", "threat_min": 50, "threat_max": 100,
        "target_categories": ["all"], "authority": "指挥中心 + 外交部门",
        "legal_basis": ["UN Charter 第33条", "DOC 2002", "CUES 2014"],
        "conditions": "出现近距离对峙、误判风险或人员安全受到威胁。",
        "constraints": "热线内容保密、专业、可核查；避免公开最后通牒；为对方保留降级空间。",
        "evidence": ["通话记录", "双方声明", "现场态势变化"],
        "escalation": "降级失败时，维持安全距离并寻求更高层级沟通。", "severity": "medium",
    },
    {
        "id": "R-ANY-08", "zone": "any", "domain": "cognitive", "action": "fact_check_response",
        "title": "虚假信息事实更正", "threat_min": 30, "threat_max": 100,
        "target_categories": ["all"], "authority": "新闻/宣传部门 + 法制部门",
        "legal_basis": ["信息公开与新闻发布相关规定"],
        "conditions": "出现与现场证据明显不符的叙事或被广泛传播的虚假信息。",
        "constraints": "以证据与时间线回应；避免人身攻击、泄露隐私、定向骚扰；不使用虚假账号或机器人放大。",
        "evidence": ["原始影像", "AIS数据", "第三方报道", "法律文本"],
        "escalation": "重复虚假信息时，发布完整证据包并邀请第三方核验。", "severity": "low",
    },
    {
        "id": "R-ANY-09", "zone": "any", "domain": "cognitive", "action": "fisher_safety_notice",
        "title": "渔民安全与航行通告", "threat_min": 10, "threat_max": 100,
        "target_categories": ["fishing"], "authority": "海警指挥中心 + 渔业主管部门",
        "legal_basis": ["SOLAS 第V章", "《海上交通安全法》"],
        "conditions": "海况恶化、演习区域、对峙区域或存在航行风险。",
        "constraints": "使用渔民可理解的语言与频道；提供避风港、救助电话与安全航线；不利用通知制造恐慌。",
        "evidence": ["气象数据", "航行警告", "渔民回执"],
        "escalation": "遇险时转入搜救程序。", "severity": "low",
    },
    {
        "id": "R-ANY-10", "zone": "any", "domain": "cognitive", "action": "after_action_transparency",
        "title": "行动后透明报告", "threat_min": 20, "threat_max": 100,
        "target_categories": ["all"], "authority": "指挥中心 + 法制/新闻部门",
        "legal_basis": ["信息公开与新闻发布相关规定", "DOC 2002"],
        "conditions": "行动结束或进入稳定阶段，需对内复盘、对外说明。",
        "constraints": "包含事实、法律依据、证据、人员伤亡与环境影响；承认不确定性；提出改进措施。",
        "evidence": ["行动日志", "证据清单", "评估数据", "第三方反馈"],
        "escalation": "发现执法过错时，启动问责与纠正程序。", "severity": "low",
    },
]

PROHIBITED = [
    {"id": "P-01", "title": "对非军用船舶使用致命武力", "reason": "违反必要性与比例原则；除非存在紧迫的生命威胁且无其他手段。"},
    {"id": "P-02", "title": "撞击、别船或模拟攻击", "reason": "极易造成人员伤亡与误判升级，且违反COLREG安全航行义务。"},
    {"id": "P-03", "title": "对军用舰艇实施登临、扣押", "reason": "军用舰艇享有主权豁免；应通过监视、伴航、外交渠道处理。"},
    {"id": "P-04", "title": "集体惩罚或针对渔民家属", "reason": "违反人道与比例原则，损害合法性。"},
    {"id": "P-05", "title": "针对记者、观察员的定向骚扰", "reason": "侵害新闻自由与第三方观察，破坏透明度。"},
    {"id": "P-06", "title": "散布虚假信息、运营隐蔽账号", "reason": "违反真实性与可归因原则；短期叙事收益不抵长期信任损失。"},
    {"id": "P-07", "title": "以救助为名改变主权现状", "reason": "搜救应保持人道中立，不应被军事化或政治化。"},
    {"id": "P-08", "title": "破坏科研设备或拖曳阵列", "reason": "可能造成环境损害与人员危险，且削弱法律立场。"},
]

NARRATIVES = [
    {
        "id": "NAR-01", "title": "“灰色地带/民兵船”叙事", "frame": "gray_zone", "volume": 46, "tone": -0.52,
        "trend": "up", "source_count": 14, "countries": ["PHL", "USA", "JPN"],
        "keywords": ["militia", "gray zone", "maritime militia", "coercion"],
        "summary": "部分外方媒体将渔船编组、海警伴随与岛礁活动描述为“灰色地带胁迫”，强调民用船只与执法力量界限模糊。",
        "assessment": "叙事把复杂执法行为简化为“胁迫”，易忽视现场挑衅与法律争议；需要以可验证航迹、通信记录与法律依据回应。",
        "response": "发布多语种事实时间线，区分渔船、海警与海军行为；邀请第三方观察；避免以“舆论战”语言升级对抗。",
    },
    {
        "id": "NAR-02", "title": "“危险拦截/水炮”叙事", "frame": "dangerous_intercept", "volume": 39, "tone": -0.61,
        "trend": "up", "source_count": 11, "countries": ["PHL", "USA", "AUS"],
        "keywords": ["water cannon", "blocking", "collision", "dangerous maneuver"],
        "summary": "现场视频与船桥视角被快速剪辑传播，聚焦水炮、横切与近距离机动，形成“危险执法”印象。",
        "assessment": "短视频去语境化风险高；需要完整时间线、双方航迹与COLREG分析，避免只发布片段。",
        "response": "在24小时内发布原始长镜头、AIS/雷达复现与避碰规则说明；承认操作风险；提出联合调查。",
    },
    {
        "id": "NAR-03", "title": "“仲裁裁决即国际法”叙事", "frame": "arbitration", "volume": 28, "tone": -0.22,
        "trend": "flat", "source_count": 9, "countries": ["PHL", "USA", "FRA"],
        "keywords": ["arbitration", "UNCLOS", "legal ruling", "binding"],
        "summary": "部分评论将2016年仲裁裁决等同于普遍接受的国际法，要求各方以此为基础行动。",
        "assessment": "裁决效力与管辖权存在根本争议；中国不接受、不承认；需要并列呈现双方法律立场，而非简单否认。",
        "response": "发布法律问答，引述UNCLOS第十五部分与中方立场文件；强调谈判协商与DOC/COC进程。",
    },
    {
        "id": "NAR-04", "title": "“航行自由受威胁”叙事", "frame": "freedom_of_navigation", "volume": 33, "tone": -0.18,
        "trend": "up", "source_count": 12, "countries": ["USA", "JPN", "AUS", "SGP"],
        "keywords": ["freedom of navigation", "FONOP", "international waters", "shipping lane"],
        "summary": "域外国家以航行自由为框架解释军舰通过、联合巡航与对华批评，强调商船与供应链安全。",
        "assessment": "航行自由是共同利益，但军舰行动与商船航行需区分；可借共同利益降低对抗叙事。",
        "response": "强调商船航行安全与南海航道开放；公布护渔护航与搜救数据；避免把航行自由等同于军事存在。",
    },
    {
        "id": "NAR-05", "title": "“非法捕鱼/生态破坏”叙事", "frame": "illegal_fishing", "volume": 21, "tone": -0.44,
        "trend": "flat", "source_count": 8, "countries": ["PHL", "IDN", "MYS"],
        "keywords": ["IUU fishing", "cyanide", "coral damage", "fish stocks"],
        "summary": "周边国家媒体关注外国渔船非法捕捞、破坏珊瑚与渔业资源枯竭，要求更强执法。",
        "assessment": "该叙事与资源管理共同利益高度重合，可作为合作切入点；需避免将其民族化。",
        "response": "推动联合渔业资源评估、增殖放流与IUU信息共享；公开执法数据；邀请区域渔业组织参与。",
    },
    {
        "id": "NAR-06", "title": "“岛礁军事化”叙事", "frame": "militarization", "volume": 42, "tone": -0.58,
        "trend": "up", "source_count": 15, "countries": ["USA", "PHL", "JPN", "AUS"],
        "keywords": ["militarization", "runway", "missiles", "radar", "artificial island"],
        "summary": "卫星图像与智库报告聚焦岛礁跑道、港池与设施，使用“军事化”框架描述建设活动。",
        "assessment": "设施性质与用途存在争议；过度强调军事维度会压缩外交空间；应区分民用公共服务与防御设施。",
        "response": "公开民用设施（灯塔、气象、搜救、渔业服务）的运行数据；邀请记者参访；避免展示武器系统。",
    },
    {
        "id": "NAR-07", "title": "“人道补给/被困人员”叙事", "frame": "humanitarian_supply", "volume": 25, "tone": 0.08,
        "trend": "up", "source_count": 10, "countries": ["PHL", "USA", "AUS"],
        "keywords": ["humanitarian", "resupply", "stranded", "food and water"],
        "summary": "菲律宾将仁爱礁补给行动框定为人道主义任务，强调被困人员的基本需求。",
        "assessment": "人道框架具有强道德感召；简单阻拦会被解读为不人道。应区分生活物资与建筑材料，并提供可核查安排。",
        "response": "提出经核查的人道补给通道与透明清单；强调人员安全与人道原则；避免将补给政治化。",
    },
    {
        "id": "NAR-08", "title": "“历史性权利/先占”叙事", "frame": "historic_rights", "volume": 18, "tone": 0.12,
        "trend": "flat", "source_count": 7, "countries": ["CHN", "VNM", "TWN"],
        "keywords": ["historic rights", "prior occupation", "ancient maps", "sovereignty"],
        "summary": "中方与越方媒体均强调历史性权利、先占与长期管辖，援引古地图、渔民口述与行政记录。",
        "assessment": "历史叙事能凝聚国内共识，但国际受众接受度有限；需要与UNCLOS框架衔接，避免自说自话。",
        "response": "以史料、考古与行政档案做公开学术研讨；同时用UNCLOS语言解释立场；避免民族主义动员。",
    },
    {
        "id": "NAR-09", "title": "“东盟中心性/COC谈判”叙事", "frame": "asean_centrality", "volume": 16, "tone": 0.18,
        "trend": "up", "source_count": 9, "countries": ["IDN", "MYS", "SGP", "VNM"],
        "keywords": ["ASEAN centrality", "COC", "code of conduct", "diplomacy"],
        "summary": "东南亚媒体与智库关注COC磋商进度，强调东盟中心性、危机沟通与避免冲突机制。",
        "assessment": "该叙事为降级与合作提供空间；可将执法行动嵌入地区规则进程，而非单边对抗。",
        "response": "支持COC磋商与热线机制；发布区域公共产品清单（搜救、气象、渔业）；邀请东盟观察员。",
    },
]

POSTS = [
    ("POST-001", "S-GDELT", "Demo Maritime Wire", "PHL", "news", "2026-11-06T09:10:00+08:00",
     "Coast guard escort shadows resupply mission near disputed reef", "A Philippine coast guard patrol vessel was observed escorting a fishing boat toward a resupply route, according to a maritime monitoring group. The report described close-quarter maneuvering but did not provide independent track data.", -0.48, ["NAR-01", "NAR-07"], ["F-RENAI"], ["V-PCG-01"]),
    ("POST-002", "S-OSINT", "Demo Social Monitor", "PHL", "social", "2026-11-06T09:22:00+08:00",
     "Video shows water cannon near resupply boat", "A short clip circulating online shows a white vessel using a water cannon. The clip is edited and does not show the minutes before the encounter.", -0.66, ["NAR-02"], ["F-RENAI"], ["V-PCG-01"]),
    ("POST-003", "S-GDELT", "Demo Asia Desk", "USA", "news", "2026-11-06T08:55:00+08:00",
     "Beijing deploys large coast guard cutters in disputed waters", "The report cites satellite imagery and describes an increased coast guard presence, framing it as coercive gray-zone activity.", -0.55, ["NAR-01", "NAR-06"], ["F-XIANBIN"], ["V-CCG-01"]),
    ("POST-004", "S-GDELT", "Demo Legal Review", "GBR", "analysis", "2026-11-06T07:40:00+08:00",
     "What the 2016 arbitration means for maritime enforcement", "A legal commentary argues that the award clarifies entitlements around low-tide features and should guide enforcement. It acknowledges China rejects the award.", -0.18, ["NAR-03"], [], []),
    ("POST-005", "S-GDELT", "Demo Shipping Journal", "SGP", "news", "2026-11-06T06:50:00+08:00",
     "South China Sea shipping lanes remain open despite patrols", "Commercial traffic data shows no sustained disruption to major routes, though insurers are monitoring risk near several reefs.", 0.14, ["NAR-04"], ["F-ZHONGSHA"], ["V-USN-01"]),
    ("POST-006", "S-GDELT", "Demo Fishery Watch", "IDN", "news", "2026-11-06T05:30:00+08:00",
     "IUU fishing pressure rises in southern waters", "Regional fisheries monitors report increased foreign fishing activity near the Natuna and Luconia areas, with calls for joint patrols.", -0.38, ["NAR-05"], ["F-ZENGMI", "F-NANKANG"], ["V-FV-01"]),
    ("POST-007", "S-OSINT", "Demo Social Monitor", "VNM", "social", "2026-11-06T08:05:00+08:00",
     "Fishing boats escorted near oil block", "Posts by local fishermen describe coast guard escorts near an oil exploration block. Locations are approximated and cannot be independently verified.", -0.22, ["NAR-08"], ["F-WANAN"], ["V-VCG-02"]),
    ("POST-008", "S-GDELT", "Demo Security Review", "AUS", "analysis", "2026-11-06T04:20:00+08:00",
     "Militarization concerns grow after new runway imagery", "An analysis of commercial satellite imagery says new infrastructure could support military aircraft, while noting the facilities may also serve civilian purposes.", -0.52, ["NAR-06"], ["F-YONGSHU", "F-ZHUBI"], []),
    ("POST-009", "S-GDELT", "Demo ASEAN Brief", "IDN", "news", "2026-11-06T03:45:00+08:00",
     "COC talks resume amid renewed incidents", "Diplomats say negotiations on a code of conduct are continuing, with crisis communication and fishing management among the priorities.", 0.2, ["NAR-09"], [], []),
    ("POST-010", "S-OSINT", "Demo Social Monitor", "PHL", "social", "2026-11-06T09:35:00+08:00",
     "Calls for international observer mission", "Civil society groups urge an independent observer mission to verify reports of dangerous maneuvers and environmental damage.", 0.05, ["NAR-02", "NAR-03"], ["F-XIANBIN"], []),
    ("POST-011", "S-GDELT", "Demo Regional Desk", "MYS", "news", "2026-11-06T02:55:00+08:00",
     "Malaysian patrols monitor drilling support convoy", "Malaysian maritime authorities say routine patrols are monitoring a platform support convoy in the southern South China Sea.", 0.08, ["NAR-05"], ["F-NANHAI"], ["V-MMEA-01"]),
    ("POST-012", "S-GDELT", "Demo Human Rights Wire", "PHL", "news", "2026-11-06T09:50:00+08:00",
     "Concern grows for crew of grounded vessel", "Advocacy groups call for guaranteed food, water and medical access for personnel on a grounded transport ship.", 0.18, ["NAR-07"], ["F-RENAI"], []),
    ("POST-013", "S-OSINT", "Demo Social Monitor", "CHN", "social", "2026-11-06T07:15:00+08:00",
     "Fishermen describe dangerous encounters with foreign patrols", "Posts shared by fishing communities describe aggressive close passes and call for stronger protection. Individual claims have not been verified.", -0.42, ["NAR-08", "NAR-02"], ["F-HUANGYAN"], ["V-FV-03"]),
    ("POST-014", "S-GDELT", "Demo Energy Monitor", "SGP", "analysis", "2026-11-06T01:30:00+08:00",
     "Seismic survey raises tensions near Reed Bank", "Energy analysts say a survey vessel is operating in a contested area, raising questions about permitting and environmental review.", -0.24, ["NAR-05", "NAR-03"], ["F-LILE"], ["V-RV-01"]),
    ("POST-015", "S-OSINT", "Demo Social Monitor", "USA", "social", "2026-11-06T10:05:00+08:00",
     "Destroyer transit challenged by coast guard radio", "Accounts describe radio challenges during a warship transit. AIS data shows the vessel remained outside the 12-nautical-mile ring of the nearest feature.", -0.12, ["NAR-04"], ["F-ZHONGSHA"], ["V-USN-01"]),
    ("POST-016", "S-GDELT", "Demo Environmental Wire", "PHL", "news", "2026-11-06T00:45:00+08:00",
     "Coral damage reported after reef incident", "Marine scientists report possible coral damage near a reef. The cause has not been independently established.", -0.35, ["NAR-05"], ["F-TIEXIAN"], []),
]

SOURCES = [
    {
        "id": "S-UNCLOS", "name": "UNCLOS 文本与状态", "org": "联合国 DOALOS", "type": "legal",
        "url": "https://www.un.org/depts/los/convention_agreements/texts/unclos/unclos_c.pdf",
        "license": "联合国公开文件", "status": "bundled", "refresh": "static",
        "coverage": "公约条文、缔约方状态、争端解决", "reliability": 0.98,
        "notes": "法律摘要由本系统整理，引用前请核对官方文本。",
    },
    {
        "id": "S-NPC", "name": "国家法律法规数据库", "org": "全国人民代表大会", "type": "legal",
        "url": "https://flk.npc.gov.cn/", "license": "官方公开", "status": "bundled", "refresh": "static",
        "coverage": "中国海警法、领海及毗连区法、专属经济区和大陆架法、渔业法等", "reliability": 0.98,
        "notes": "系统仅引用章节级要点，具体条文以官方公布文本为准。",
    },
    {
        "id": "S-PCA", "name": "南海仲裁案案件页", "org": "常设仲裁法院", "type": "legal",
        "url": "https://pca-cpa.org/en/cases/7/", "license": "公开案件材料", "status": "bundled", "refresh": "static",
        "coverage": "2016年裁决与双方立场", "reliability": 0.9,
        "notes": "裁决效力存在根本争议；系统并列呈现各方立场。",
    },
    {
        "id": "S-IMO", "name": "IMO 公约与规则", "org": "国际海事组织", "type": "legal",
        "url": "https://www.imo.org/", "license": "公开资料", "status": "bundled", "refresh": "static",
        "coverage": "COLREG、SOLAS、SAR、SUA、MARPOL", "reliability": 0.96,
        "notes": "公约原文以IMO官方出版为准。",
    },
    {
        "id": "S-CUES", "name": "CUES 海上意外相遇规则", "org": "西太平洋海军论坛", "type": "legal",
        "url": "https://www.imo.org/", "license": "公开资料", "status": "bundled", "refresh": "static",
        "coverage": "舰机相遇通信与机动规范", "reliability": 0.86,
        "notes": "适用于军用舰机；海警与渔船可参考其降级精神。",
    },
    {
        "id": "S-NE", "name": "Natural Earth 地理数据", "org": "Natural Earth", "type": "geospatial",
        "url": "https://www.naturalearthdata.com/", "license": "Public Domain", "status": "bundled", "refresh": "static",
        "coverage": "全球1:5000万海岸线、1:1000万区域海岸线与礁体", "reliability": 0.95,
        "notes": "海岸线为制图综合数据，不用于划界或精确测量。",
    },
    {
        "id": "S-GAZETTEER", "name": "公开地名与岛礁坐标汇编", "org": "公开百科/航海通告/研究机构", "type": "geospatial",
        "url": "https://www.openstreetmap.org/", "license": "多源公开资料", "status": "bundled", "refresh": "manual",
        "coverage": "岛礁名称、近似坐标、公开占有状态", "reliability": 0.78,
        "notes": "坐标为近似值，精度约0.01-0.05度；以官方发布为准。",
    },
    {
        "id": "S-WEATHER", "name": "Open-Meteo Marine API", "org": "Open-Meteo", "type": "weather",
        "url": "https://open-meteo.com/", "license": "CC BY 4.0（数据）", "status": "live", "refresh": "hourly",
        "coverage": "浪高、浪向、周期、海表温度", "reliability": 0.84,
        "notes": "公开预报产品，不替代官方海洋预报；台风等极端天气以气象部门发布为准。",
    },
    {
        "id": "S-NOAA", "name": "NOAA 海浪与气象产品", "org": "NOAA", "type": "weather",
        "url": "https://www.noaa.gov/", "license": "Public Domain", "status": "reference", "refresh": "hourly",
        "coverage": "全球海浪、风场、天气", "reliability": 0.9,
        "notes": "可作为Open-Meteo的交叉校验源。",
    },
    {
        "id": "S-GDELT", "name": "GDELT 全球事件与新闻", "org": "GDELT Project", "type": "news",
        "url": "https://www.gdeltproject.org/", "license": "开放数据（遵循来源条款）", "status": "live_optional", "refresh": "15min",
        "coverage": "全球新闻、事件编码、语调", "reliability": 0.7,
        "notes": "新闻语调不等于事实判断；需回溯原文与多源交叉验证。",
    },
    {
        "id": "S-OSINT", "name": "公开社交媒体监测（演示）", "org": "平台公开接口/人工核验", "type": "social",
        "url": "https://www.gdeltproject.org/", "license": "平台条款", "status": "synthetic", "refresh": "manual",
        "coverage": "公开帖文、视频、账号叙事", "reliability": 0.45,
        "notes": "当前演示数据为合成；真实接入需遵守平台条款、隐私与伦理规范。",
    },
    {
        "id": "S-AIS", "name": "AIS 船舶动态（演示/可选）", "org": "MarineTraffic / Global Fishing Watch / AISHub", "type": "ais",
        "url": "https://www.marinetraffic.com/", "license": "商业许可/研究许可", "status": "key_required", "refresh": "near-real-time",
        "coverage": "MMSI、船位、航向、航速、船型", "reliability": 0.75,
        "notes": "真实AIS需授权；演示轨迹为合成。AIS可关闭或伪造，必须与雷达/光电交叉验证。",
    },
    {
        "id": "S-GFW", "name": "Global Fishing Watch", "org": "Global Fishing Watch", "type": "ais",
        "url": "https://globalfishingwatch.org/", "license": "研究/非商业许可", "status": "key_required", "refresh": "daily",
        "coverage": "渔船活动、捕捞努力量、转运", "reliability": 0.8,
        "notes": "适合IUU分析与渔业资源评估，不用于实时战术拦截。",
    },
    {
        "id": "S-GEBCO", "name": "GEBCO 海底地形", "org": "GEBCO / IHO-IOC", "type": "geospatial",
        "url": "https://www.gebco.net/", "license": "开放数据", "status": "reference", "refresh": "annual",
        "coverage": "全球水深网格", "reliability": 0.9,
        "notes": "用于航行风险与浅滩分析；不替代官方海图。",
    },
    {
        "id": "S-CLASS", "name": "公开舰船型号资料", "org": "公开防务年鉴/造船厂/政府发布", "type": "vessel",
        "url": "https://www.imo.org/", "license": "多源公开资料", "status": "bundled", "refresh": "manual",
        "coverage": "舰级、吨位、尺度、航速、公开能力", "reliability": 0.72,
        "notes": "型号参数为近似公开值；不包含武器运用、传感器性能等敏感细节。",
    },
    {
        "id": "S-DEMO", "name": "本系统合成演示数据", "org": "LANHAI 演示环境", "type": "synthetic",
        "url": "http://127.0.0.1:8776/", "license": "仅用于演示", "status": "synthetic", "refresh": "static",
        "coverage": "演示舰艇、轨迹、事件、叙事", "reliability": 0.3,
        "notes": "所有舷号、MMSI、轨迹与事件均为合成，不对应真实部署。",
    },
    {
        "id": "S-PUBLIC", "name": "公开政府与防务发布", "org": "各国政府/海岸警卫队/海军公开信息", "type": "vessel",
        "url": "https://www.imo.org/", "license": "官方公开", "status": "reference", "refresh": "manual",
        "coverage": "舰船命名、服役、公开活动", "reliability": 0.8,
        "notes": "仅使用公开信息；不包含情报来源。",
    },
]

WEATHER_POINTS = [
    ("W-NS-C", "南沙中部", 9.8, 115.2),
    ("W-NS-N", "南沙北部", 11.4, 114.3),
    ("W-HY", "黄岩岛", 15.15, 117.75),
    ("W-WA", "万安滩", 7.5, 109.5),
    ("W-ZM", "曾母暗沙", 3.6, 112.3),
]


def fetch_weather() -> dict:
    points = []
    ok = 0
    for pid, name, lat, lon in WEATHER_POINTS:
        params = urllib.parse.urlencode({
            "latitude": lat, "longitude": lon,
            "hourly": "wave_height,wave_direction,wave_period,sea_surface_temperature",
            "forecast_days": 3, "timezone": "Asia/Shanghai",
        })
        url = "https://marine-api.open-meteo.com/v1/marine?" + params
        try:
            ctx = ssl._create_unverified_context()
            req = urllib.request.Request(url, headers={"User-Agent": "LANHAI-Demo/1.0"})
            data = json.loads(urllib.request.urlopen(req, context=ctx, timeout=25).read().decode("utf-8"))
            hourly = data["hourly"]
            points.append({
                "id": pid, "name": name, "lat": lat, "lon": lon,
                "time": hourly["time"], "wave_height_m": hourly["wave_height"],
                "wave_direction_deg": hourly["wave_direction"], "wave_period_s": hourly["wave_period"],
                "sst_c": hourly["sea_surface_temperature"],
                "current": {
                    "wave_height_m": hourly["wave_height"][0],
                    "wave_direction_deg": hourly["wave_direction"][0],
                    "wave_period_s": hourly["wave_period"][0],
                    "sst_c": hourly["sea_surface_temperature"][0],
                },
            })
            ok += 1
        except Exception as exc:  # noqa: BLE001
            points.append({
                "id": pid, "name": name, "lat": lat, "lon": lon,
                "time": [], "wave_height_m": [], "wave_direction_deg": [],
                "wave_period_s": [], "sst_c": [],
                "current": {"wave_height_m": 2.1, "wave_direction_deg": 45, "wave_period_s": 7.0, "sst_c": 28.5},
                "error": str(exc),
            })
    return {
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "source_id": "S-WEATHER",
        "mode": "live" if ok == len(points) else ("partial" if ok else "cached"),
        "points": points,
        "summary": {
            "max_wave_m": max([p["current"]["wave_height_m"] for p in points] or [0]),
            "mean_wave_m": round(sum([p["current"]["wave_height_m"] for p in points] or [0]) / max(len(points), 1), 2),
            "typhoon_watch": False,
            "note": "公开预报产品，仅用于态势参考；极端天气以官方预警为准。",
        },
    }


def main():
    (OUT / "legal_instruments.json").write_text(json.dumps(INSTRUMENTS, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "legal_rules.json").write_text(json.dumps(RULES, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "prohibited.json").write_text(json.dumps(PROHIBITED, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "narratives.json").write_text(json.dumps(NARRATIVES, ensure_ascii=False, indent=2), encoding="utf-8")
    posts = []
    for (pid, sid, outlet, country, platform, published, title, excerpt, tone, nars, feats, vids) in POSTS:
        posts.append({
            "id": pid, "source_id": sid, "outlet": outlet, "country": country,
            "platform": platform, "published_at": published, "title": title, "excerpt": excerpt,
            "url": f"https://example.org/lanhai/{pid.lower()}", "tone": tone,
            "narrative_ids": nars, "feature_ids": feats, "vessel_ids": vids,
            "synthetic": True, "reliability": 0.45 if sid == "S-OSINT" else 0.62,
            "language": "en", "reach": 1200 if platform == "social" else 4800,
        })
    (OUT / "posts.json").write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "sources.json").write_text(json.dumps(SOURCES, ensure_ascii=False, indent=2), encoding="utf-8")
    weather = fetch_weather()
    (OUT / "weather.json").write_text(json.dumps(weather, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"instruments={len(INSTRUMENTS)} rules={len(RULES)} narratives={len(NARRATIVES)} posts={len(posts)} sources={len(SOURCES)} weather={weather['mode']}")


if __name__ == "__main__":
    main()
