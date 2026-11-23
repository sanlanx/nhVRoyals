"""Orchestrated public-data refresh and validation status."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .config import CST, DATA, VAR
from .ingest import refresh_news, refresh_weather
from .validation import dataset_version, validate


def read_status() -> dict | None:
    path = VAR / "data_status.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def refresh_all(dataset, store=None, include_news: bool = True) -> dict:
    VAR.mkdir(parents=True, exist_ok=True)
    started = datetime.now(CST).isoformat(timespec="seconds")
    errors = []
    weather_result = None
    news_result = None
    try:
        weather_result = refresh_weather(dataset, store)
    except Exception as exc:  # noqa: BLE001
        errors.append("weather: " + str(exc)[:240])
    if include_news:
        try:
            news_result = refresh_news(dataset, "South China Sea", 20, store)
            if news_result.get("ok"):
                live = [p for p in dataset.posts if not p.get("synthetic")]
                (VAR / "posts_live.json").write_text(json.dumps(live, ensure_ascii=False, indent=2), encoding="utf-8")
            elif news_result.get("error"):
                errors.append("news: " + str(news_result["error"])[:240])
        except Exception as exc:  # noqa: BLE001
            errors.append("news: " + str(exc)[:240])
    validation = validate(dataset)
    status = {
        "ok": validation["ok"] and not errors,
        "partial": bool(errors),
        "started_at": started,
        "finished_at": datetime.now(CST).isoformat(timespec="seconds"),
        "weather": {
            "ok": weather_result is not None,
            "mode": (weather_result or {}).get("mode"),
            "generated_at": (weather_result or {}).get("generated_at"),
            "max_wave_m": ((weather_result or {}).get("summary") or {}).get("max_wave_m"),
            "errors": (weather_result or {}).get("errors", []),
        },
        "news": {
            "ok": bool((news_result or {}).get("ok")),
            "fetched": (news_result or {}).get("fetched", 0),
            "added": (news_result or {}).get("added", 0),
            "error": (news_result or {}).get("error"),
        },
        "validation": validation,
        "version": dataset_version(),
        "errors": errors,
        "boundary": "公开源刷新；失败会保留缓存并记录错误，不伪造成功。",
    }
    (VAR / "data_status.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    if store:
        store.add_ingest("S-DATA-ALL", "ok" if not errors else "partial", {
            "weather": status["weather"]["mode"],
            "news_added": status["news"]["added"],
            "errors": errors,
            "validation": validation["overall"],
        })
    return status
