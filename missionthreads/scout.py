"""What a finished Cyber Terrain Scout run knows about chosen assets.

This is the only module that knows the layout of Scout's output folder. It reads ``results.json``,
``normalized/findings.csv`` and ``normalized/flows.csv``, and never writes to the folder.
"""
from __future__ import annotations

import csv
import json
import os
from collections.abc import Iterable
from dataclasses import dataclass

from .errors import UserError

SCHEMA_VERSION = 1                       # the results.json layout this reads

SCANNED, NOT_SCANNED, SCAN_UNKNOWN = "scanned", "not scanned", "no scan record"
OBSERVED, NOT_OBSERVED, NO_TELEMETRY = "observed", "not observed", "no telemetry"


@dataclass(frozen=True)
class Use:
    """Completed sessions from other hosts to one service (or to any service of a host)."""
    status: str
    sessions: int = 0
    clients: int = 0


class ScoutRun:
    """Evidence about ``assets`` from the run saved in ``folder``."""

    def __init__(self, folder: str, assets: Iterable[str]):
        self._assets = set(assets)
        self._res = _load_results(os.path.join(folder, "results.json"))
        self._hosts = {h["host"]: h for h in self._res["hosts"]}
        coverage = self._res["coverage"]
        self._scanned = set(coverage["scanned_not_seen"]) | self._hosts_with_findings(folder)
        self._not_scanned = {s["ip"] for s in coverage["active_servers_not_scanned"]}
        self._seen: set[str] = set()                              # assets in at least one session
        self._sessions: dict[tuple[str, str], int] = {}           # (asset, service) -> completed sessions
        self._clients: dict[tuple[str, str], set[str]] = {}
        self._read_flows(os.path.join(folder, "normalized", "flows.csv"))

    @property
    def generated(self) -> str:
        return str(self._res.get("generated") or "")

    def hostname(self, asset: str) -> str:
        return self._hosts.get(asset, {}).get("hostname") or ""

    def priority(self, asset: str) -> str:
        """Scout's worst finding priority for the asset (P1 to P4), or "" when it has none."""
        return self._hosts.get(asset, {}).get("priority") or ""

    def scan(self, asset: str) -> str:
        if asset in self._scanned:
            return SCANNED
        if asset in self._not_scanned or not self._res["summary"]["vulnerability_data_available"]:
            return NOT_SCANNED
        return SCAN_UNKNOWN

    def use(self, asset: str, service: str = "") -> Use:
        key = (asset, service)
        if key in self._sessions:
            return Use(OBSERVED, self._sessions[key], len(self._clients[key]))
        return Use(NOT_OBSERVED if asset in self._seen else NO_TELEMETRY)

    def _hosts_with_findings(self, folder: str) -> set[str]:
        """Hosts with any finding. findings.csv also has the Info ones, which Scout does not score."""
        if not self._res["summary"]["vulnerability_data_available"]:
            return set()
        path = os.path.join(folder, "normalized", "findings.csv")
        try:
            with open(path, encoding="utf-8", newline="") as fh:
                return set(self._hosts) | {row["host_ip"] for row in csv.DictReader(fh)}
        except (OSError, KeyError, UnicodeDecodeError, csv.Error) as exc:
            raise UserError(f"Cannot read {path}, which says which hosts were scanned") from exc

    def _read_flows(self, path: str) -> None:
        scanners = set(self._res["summary"].get("scanner_ips") or ())
        try:
            with open(path, encoding="utf-8", newline="") as fh:
                for row in csv.DictReader(fh):
                    src, dst = row["src_ip"], row["dst_ip"]
                    self._seen |= self._assets & {src, dst}
                    # the vulnerability scanner's probes show the host is covered, not that it is used
                    if (dst not in self._assets or src == dst or src in scanners
                            or row["action"] != "allow" or row["established"] != "True"):
                        continue
                    for service in ("", f"{row['dst_port']}/{row['proto']}"):
                        key = (dst, service)
                        self._sessions[key] = self._sessions.get(key, 0) + 1
                        self._clients.setdefault(key, set()).add(src)
        except FileNotFoundError as exc:
            raise UserError(f"{path} was not found. Run Scout again with full copies turned on (without "
                            "--no-normalized-copies or 'Skip full copies').") from exc
        except (OSError, KeyError, UnicodeDecodeError, csv.Error) as exc:
            raise UserError(f"{path} is not a Scout flows file") from exc


def _load_results(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            res = json.load(fh)
    except OSError as exc:
        raise UserError(f"Cannot read {path}. Give the output folder of a finished Scout run.") from exc
    except ValueError as exc:
        raise UserError(f"{path} is not valid JSON") from exc
    version = res.get("schema_version") if isinstance(res, dict) else None
    if version != SCHEMA_VERSION:
        raise UserError(f"{path} has results version {version}; this tool reads version {SCHEMA_VERSION}")
    try:
        res["hosts"], res["summary"]["vulnerability_data_available"]
        res["coverage"]["scanned_not_seen"], res["coverage"]["active_servers_not_scanned"]
    except (KeyError, TypeError) as exc:
        raise UserError(f"{path} is missing parts of a Scout result") from exc
    return res
