"""Rank assets by how much the missions depend on them.

The order is a fixed list of comparisons, not a score, so every position can be explained:

  1. the most important mission the asset supports
  2. no declared fallback in that mission before one with a fallback
  3. more mission steps supported before fewer
  4. blind spots (not scanned, or the need not seen in traffic) before known assets
  5. Scout's worst finding priority, P1 first

What a mission needs (1-3) always outweighs what is known about the asset (4-5).
"""
from __future__ import annotations

from dataclasses import dataclass

from .scout import NO_TELEMETRY, NOT_OBSERVED, NOT_SCANNED, SCAN_UNKNOWN, ScoutRun, Use
from .threads import Need


@dataclass(frozen=True)
class Terrain:
    """One asset, why it matters and what is known about it."""
    asset: str
    hostname: str
    needs: tuple[tuple[Need, Use], ...]
    scan: str
    priority: str                        # Scout's P1 to P4, or ""

    @property
    def irreplaceable(self) -> bool:
        """Its most important mission needs it somewhere with no declared fallback."""
        top = min(n.priority for n, _ in self.needs)
        return any(n.priority == top and not n.fallbacks for n, _ in self.needs)

    @property
    def steps(self) -> int:
        return len({(n.mission, n.step) for n, _ in self.needs})

    @property
    def blind_spots(self) -> tuple[str, ...]:
        out = []
        if self.scan == NOT_SCANNED:
            out.append("it was not scanned")
        elif self.scan == SCAN_UNKNOWN:
            out.append("the run has no scan record for it")
        if any(u.status == NO_TELEMETRY for _, u in self.needs):
            out.append("the sensors never saw it")
        unseen = sorted({n.service or "any service" for n, u in self.needs if u.status == NOT_OBSERVED})
        if unseen:
            out.append(f"no completed session to {', '.join(unseen)} was seen")
        return tuple(out)

    @property
    def reason(self) -> str:
        first = min((n for n, _ in self.needs), key=lambda n: (n.priority, bool(n.fallbacks), n.step))
        text = f"{first.mission} (priority {first.priority}) needs it for step {first.step}, {first.purpose}"
        if self.steps > 1:
            text += f"; it supports {self.steps} steps in all"
        text += ". " + ("No fallback is declared." if self.irreplaceable else
                        f"Declared fallback: {', '.join(first.fallbacks)}.")
        if self.blind_spots:
            text += f" Blind spot: {'; '.join(self.blind_spots)}."
        if self.priority:
            text += f" Scout's worst finding is {self.priority}."
        return text

    def _order(self) -> tuple:
        return (min(n.priority for n, _ in self.needs), not self.irreplaceable, -self.steps,
                not self.blind_spots, self.priority or "P9", self.asset)


def rank(needs: list[Need], run: ScoutRun) -> list[Terrain]:
    """Every asset the missions need, most important first."""
    by_asset: dict[str, list[Need]] = {}
    for need in needs:
        by_asset.setdefault(need.asset, []).append(need)
    return sorted((Terrain(asset, run.hostname(asset),
                           tuple((n, run.use(asset, n.service)) for n in own),
                           run.scan(asset), run.priority(asset))
                   for asset, own in by_asset.items()), key=Terrain._order)


def as_dict(position: int, t: Terrain) -> dict:
    return {"rank": position, "asset": t.asset, "hostname": t.hostname, "scan": t.scan,
            "priority": t.priority or None, "irreplaceable": t.irreplaceable, "steps": t.steps,
            "blind_spots": list(t.blind_spots), "reason": t.reason,
            "needs": [{"mission": n.mission, "mission_priority": n.priority, "step": n.step,
                       "purpose": n.purpose, "service": n.service or None, "fallbacks": list(n.fallbacks),
                       "traffic": u.status, "sessions": u.sessions, "clients": u.clients}
                      for n, u in t.needs]}

