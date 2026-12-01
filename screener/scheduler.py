"""Which stocks get fresh fundamentals today (spec §5.2)."""
from __future__ import annotations


def pick_batch(universe: list[str], last_fetched: dict[str, str | None],
               recent_reporters: set[str], n: int) -> list[str]:
    """Recent reporters first, then never-fetched, then oldest fetch; ties by ticker."""
    def key(t: str):
        fetched = last_fetched.get(t)
        return (t not in recent_reporters, fetched is not None, fetched or "", t)

    return sorted(universe, key=key)[:n]
