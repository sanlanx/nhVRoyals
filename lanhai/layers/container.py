"""Composition root for the four-layer architecture."""
from __future__ import annotations

import time

from .. import __version__
from ..config import DATA_BOUNDARY, DISCLAIMER
from .agent import AgentLayer
from .business import BusinessLayer
from .data import DataLayer
from .ontology import OntologyLayer


class ServiceContainer:
    """Constructs layers in dependency order and exposes one architecture view."""

    def __init__(self, dataset, store=None):
        self.started = time.time()
        self.data = DataLayer(dataset, store)
        self.ontology = OntologyLayer(self.data)
        self.agents = AgentLayer(self.ontology, self.data, store)
        self.business = BusinessLayer(self.data, self.ontology, store)

    def refresh(self):
        self.data.refresh(include_news=False)
        self.ontology.refresh()
        self.agents = AgentLayer(self.ontology, self.data, getattr(self.data, "store", None))
        return self.health()

    def architecture(self) -> dict:
        return {
            "product": "澜海 LANHAI",
            "version": __version__,
            "architecture": "four-layer / data → dynamic ontology → agents & skills → business",
            "uptime_s": round(time.time() - self.started, 1),
            "layers": [
                {"id": "data", "name": "数据层", "role": "收集、标准化、来源治理、融合",
                 **self.data.status()},
                {"id": "ontology", "name": "动态本体层", "role": "对象/关系/动作/函数/规则映射",
                 **self.ontology.status()},
                {"id": "agent", "name": "AGENT 管理层", "role": "智能体定义、能力、SKILL、编排与运行管理",
                 **self.agents.status()},
                {"id": "business", "name": "业务层", "role": "态势、威胁、预警、法律、认知、方案",
                 **self.business.status()},
            ],
            "interfaces": {
                "data": ["snapshot", "normalize", "sources", "validate", "version", "refresh"],
                "ontology": ["schema", "objects", "object", "graph", "execute_action", "call_function", "evaluate_rules"],
                "agents": ["agents", "skills", "orchestrations", "run", "runs"],
                "business": ["overview", "situation", "threats", "warnings", "legal", "cognitive", "plans"],
            },
            "flow": [
                "DataLayer.normalize → objects/links",
                "OntologyLayer maps objects/links + actions/functions/rules",
                "AgentLayer selects skills and executes DAG",
                "BusinessLayer exposes situation/threat/warning/legal/cognitive/plan services",
            ],
            "boundaries": [DISCLAIMER, DATA_BOUNDARY],
        }

    def health(self) -> dict:
        return {
            "ok": True,
            "version": __version__,
            "layers": {
                "data": self.data.status()["objects"],
                "ontology": self.ontology.status()["objects"],
                "agent": self.agents.status()["skills"],
                "business": self.business.status()["services"],
            },
            "services": 4,
            "warnings": self.business.warning.active()["counts"]["total"],
            "uptime_s": round(time.time() - self.started, 1),
        }
