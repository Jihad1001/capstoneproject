"""Loads per-domain settings (trusted sources, rules, disclaimers) from domains/*.json.

Adding a new domain = adding one JSON file. No code changes.
"""
import json
from functools import lru_cache
from typing import Any, Dict, List

from .. import config


class UnknownDomain(Exception):
    pass


@lru_cache(maxsize=1)
def available_domains() -> List[str]:
    return sorted(p.stem for p in config.DOMAINS_DIR.glob("*.json"))


@lru_cache(maxsize=None)
def load_domain(name: str) -> Dict[str, Any]:
    # Only names that match an existing file are accepted (no path tricks).
    if name not in available_domains():
        raise UnknownDomain(name)
    with open(config.DOMAINS_DIR / f"{name}.json", encoding="utf-8") as f:
        return json.load(f)
