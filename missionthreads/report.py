"""Write the ranked terrain as Markdown for people and JSON for scripts."""
from __future__ import annotations

import html
import json
import os
import re

from .terrain import Terrain, as_dict


def write(ranked: list[Terrain], generated: str, outdir: str) -> list[str]:
    """Write both files into ``outdir`` and return their paths."""
    os.makedirs(outdir, exist_ok=True)
    data = {"schema_version": 1, "scout_run_generated": generated,
            "terrain": [as_dict(i, t) for i, t in enumerate(ranked, 1)]}
    contents = {"mission_terrain.md": markdown(ranked, generated),
                "mission_terrain.json": json.dumps(data, indent=2, ensure_ascii=False) + "\n"}
    paths = []
    for name, text in contents.items():
        paths.append(os.path.join(outdir, name))
        with open(paths[-1], "w", encoding="utf-8") as fh:
            fh.write(text)
    return paths


def markdown(ranked: list[Terrain], generated: str) -> str:
    blind = sum(bool(t.blind_spots) for t in ranked)
    single = sum(t.irreplaceable for t in ranked)
    lines = ["# Mission terrain", "",
             f"{len(ranked)} assets support the missions. {single} have no declared fallback and "
             f"{blind} have a blind spot.", "",
             f"Evidence: Cyber Terrain Scout run generated {_text(generated) or 'at an unknown time'}.", "",
             "| Rank | Asset | Supports | Fallback | Traffic | Scan | Scout priority |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for i, t in enumerate(ranked, 1):
        supports = "<br>".join(f"{_text(n.mission)}, step {n.step}" for n, _ in t.needs)
        fallback = "<br>".join(", ".join(n.fallbacks) or "**None**" for n, _ in t.needs)
        traffic = "<br>".join(f"{n.service or 'any'}: {u.status}"
                              + (f" ({_count(u.sessions, 'session')}, {_count(u.clients, 'client')})" if u.sessions else "")
                              for n, u in t.needs)
        scan = t.scan if t.scan == "scanned" else f"**{t.scan}**"
        lines.append(f"| {i} | {_name(t)} | {supports} | {fallback} | {traffic} "
                     f"| {scan} | {t.priority or ('none' if t.scan == 'scanned' else 'unknown')} |")
    lines += ["", "## Why each asset ranks where it does", ""]
    lines += [f"{i}. **{_name(t)}**: {_text(t.reason)}" for i, t in enumerate(ranked, 1)]
    lines += ["", "Missions, steps and fallbacks are what the thread file declares. \"Not observed\" means these "
              "sensors did not record it, not that it does not happen.", ""]
    return "\n".join(lines)


def _name(t: Terrain) -> str:
    return f"{t.asset} {_text(t.hostname)}".rstrip()


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" + ("" if n == 1 else "s")


def _text(value: str) -> str:
    """A value from an input file, made safe to put in a Markdown table cell."""
    flat = html.escape(" ".join(str(value).split()), quote=False)
    return re.sub(r"([\\|*_`\[\]])", r"\\\1", flat)
