"""Runtime configuration and safety boundaries."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
STATIC = ROOT / "static"
VAR = Path(os.environ.get("LANHAI_VAR", ROOT / "var"))
DB_PATH = Path(os.environ.get("LANHAI_DB", VAR / "lanhai.db"))
HOST = os.environ.get("LANHAI_HOST", "127.0.0.1")
PORT = int(os.environ.get("LANHAI_PORT", "8776"))
CST = timezone(timedelta(hours=8))
SCENARIO_START = "2026-11-06T00:00:00+08:00"
SCENARIO_NOW = "2026-11-06T14:00:00+08:00"
TRACK_STEP_MIN = 30
TRACK_POINTS = 49
DISCLAIMER = (
    "本系统为公开数据驱动的技术演示原型，不是作战系统、不是执法指挥系统，也不构成法律意见。"
    "所有舷号、MMSI、轨迹、事件与叙事均为合成或明确标注的公开示例；不得据此对真实船舶、人员或设施采取行动。"
    "任何真实执法行动必须由有权机关依照法律、比例原则和人道原则逐案审查。"
)
DATA_BOUNDARY = (
    "仅使用公开地理、法律、气象与媒体资料；不接入机密情报、不提供武器运用数据、不实施隐蔽影响行动。"
    "认知域模块只支持真实、可归因、可核验的公共沟通，明确禁止虚假信息、机器人放大与定向骚扰。"
)
ROLES = {
    "observer": "观察员（只读）",
    "staff": "参谋（可生成草案）",
    "legal": "法制（法律审核）",
    "commander": "指挥员（可批准）",
}


def now() -> datetime:
    return datetime.now(CST)


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def scenario_dt() -> datetime:
    return parse_time(SCENARIO_NOW)
