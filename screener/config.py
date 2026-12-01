from __future__ import annotations

from dataclasses import dataclass, fields

import yaml


@dataclass(frozen=True)
class Settings:
    fundamentals_per_day: int = 100
    delay_min: float = 2
    delay_max: float = 4
    recent_earnings_days: int = 3
    max_rate_limit_hits: int = 3


def load_settings(path: str = "config/settings.yaml") -> Settings:
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except FileNotFoundError:
        data = {}
    known = {f.name for f in fields(Settings)}
    return Settings(**{k: v for k, v in data.items() if k in known})
