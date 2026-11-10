# fichier: app/domain/layout.py   —   INCHANGÉ (V2)
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ElementType(str, Enum):
    """Types de blocs reconnus par le parser layout-aware (source unique)."""

    TABLE = "TABLE"
    PARAGRAPH = "PARAGRAPH"
    HEADING = "HEADING"
    KEY_VALUE = "KEY_VALUE"


@dataclass
class LayoutElement:
    type: ElementType
    text: str


@dataclass
class PageContent:
    page_number: int
    elements: list[LayoutElement] = field(default_factory=list)
