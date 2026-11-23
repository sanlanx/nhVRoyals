"""LANHAI layered architecture (v2.0).

data → dynamic ontology → agents/skills/orchestration → business services
"""
from .container import ServiceContainer

__all__ = ["ServiceContainer"]
