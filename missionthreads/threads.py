"""Mission threads: the CSV that says which systems each step of a mission needs.

    mission,priority,step,purpose,asset,service,group
    Customer portal,1,1,Receive request,10.10.1.10,443/tcp,
    Customer portal,1,2,Process request,10.10.1.20,8009/tcp,

One row is one need. ``priority`` 1 is the most important mission. ``service`` is port/protocol, or
empty for the whole host. Rows of one step that share a ``group`` can stand in for each other.
``service`` and ``group`` are optional columns; ``#`` starts a comment line.
"""
from __future__ import annotations

import csv
import ipaddress
import re
from dataclasses import dataclass

from .errors import UserError

REQUIRED = ("mission", "priority", "step", "purpose", "asset")
OPTIONAL = ("service", "group")


@dataclass(frozen=True)
class Need:
    """One step of a mission needs one service on one asset."""
    mission: str
    priority: int
    step: int
    purpose: str
    asset: str
    service: str = ""                    # "443/tcp", or "" for the whole host
    fallbacks: tuple[str, ...] = ()      # other assets declared able to do the same job


def read(path: str) -> list[Need]:
    """The needs in file order. Raises UserError naming the line for anything that is not valid."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            reader = csv.reader(fh)
            rows = [(reader.line_num, [c.strip() for c in row]) for row in reader]
    except OSError as exc:
        raise UserError(f"Cannot read {path}: {exc.strerror}") from exc
    except (UnicodeDecodeError, csv.Error) as exc:
        raise UserError(f"{path} is not a UTF-8 CSV file: {exc}") from exc
    rows = [(n, row) for n, row in rows if any(row) and not row[0].startswith("#")]
    if not rows:
        raise UserError(f"{path} is empty; expected a header row: {','.join(REQUIRED + OPTIONAL)}")

    header = [h.lower() for h in rows[0][1]]
    _check_header(path, header)
    parsed = [(line, _parse(path, line, header, row)) for line, row in rows[1:]]
    if not parsed:
        raise UserError(f"{path} has a header row but no needs")
    _check_consistent(path, parsed)

    groups: dict[tuple, set[str]] = {}
    for _, (need, group) in parsed:
        if group:
            groups.setdefault((need.mission, need.step, group), set()).add(need.asset)
    return [Need(**{**vars(need), "fallbacks": tuple(sorted(
                groups.get((need.mission, need.step, group), set()) - {need.asset}))})
            for _, (need, group) in parsed]


def _check_header(path: str, header: list[str]) -> None:
    missing = [c for c in REQUIRED if c not in header]
    # an unknown column is refused, so a misspelled "group" cannot silently hide a fallback
    unknown = [c or "(blank)" for c in header if c not in REQUIRED + OPTIONAL]
    repeated = sorted({c for c in header if header.count(c) > 1})
    for problem, columns in (("is missing", missing), ("has unknown", unknown), ("repeats", repeated)):
        if columns:
            raise UserError(f"{path} {problem} column(s): {', '.join(columns)}")


def _parse(path: str, line: int, header: list[str], row: list[str]) -> tuple[Need, str]:
    def fail(message: str):
        raise UserError(f"{path} line {line}: {message}")

    if len(row) > len(header):
        fail(f"has {len(row)} values for {len(header)} columns; quote any value that contains a comma")
    cell = {**dict.fromkeys(OPTIONAL, ""), **dict.fromkeys(header, ""), **dict(zip(header, row))}
    for column in REQUIRED:
        if not cell[column]:
            fail(f"'{column}' is empty")
    for column in ("priority", "step"):
        if not re.fullmatch(r"[1-9][0-9]{0,5}", cell[column]):
            fail(f"'{column}' must be a whole number from 1, not '{cell[column]}'")
    try:
        asset = str(ipaddress.ip_address(cell["asset"]))
    except ValueError:
        fail(f"'{cell['asset']}' is not an IP address")
    service = cell["service"].lower()
    match = re.fullmatch(r"([0-9]{1,5})/(tcp|udp)", service)
    if service and not (match and 1 <= int(match[1]) <= 65535):
        fail(f"service '{cell['service']}' must look like 443/tcp or 53/udp")
    if match:
        service = f"{int(match[1])}/{match[2]}"
    return Need(cell["mission"], int(cell["priority"]), int(cell["step"]), cell["purpose"],
                asset, service), cell["group"]


def _check_consistent(path: str, parsed: list) -> None:
    priority: dict[str, int] = {}
    seen: dict[tuple, int] = {}
    for line, (need, _) in parsed:
        if priority.setdefault(need.mission, need.priority) != need.priority:
            raise UserError(f"{path} line {line}: '{need.mission}' has priority {need.priority} here "
                            f"and {priority[need.mission]} above")
        key = (need.mission, need.step, need.asset, need.service)
        if key in seen:
            raise UserError(f"{path} line {line}: repeats the need on line {seen[key]}")
        seen[key] = line
