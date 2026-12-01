"""Tests for the translation files."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "custom_components" / "keyhelp"


def _keys(data: dict, prefix: str = "") -> set[str]:
    """Return all leaf keys of a nested translation dictionary."""
    keys: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys |= _keys(value, path)
        else:
            keys.add(path)
    return keys


def _load(path: Path) -> dict:
    """Load a JSON translation file."""
    return json.loads(path.read_text(encoding="utf-8"))


def test_translations_contain_all_source_keys() -> None:
    """Test that German and English expose every key from strings.json."""
    source = _keys(_load(ROOT / "strings.json"))
    for language in ("de", "en"):
        translated = _keys(_load(ROOT / "translations" / f"{language}.json"))
        assert translated == source, language
