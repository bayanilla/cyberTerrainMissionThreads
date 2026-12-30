"""Small thread files and Scout run folders for the tests."""
import csv
import json
import os
import tempfile
import unittest

HEADER = "mission,priority,step,purpose,asset,service,group"
FLOW = {"src_ip": "10.0.9.9", "dst_ip": "", "dst_port": "443", "proto": "tcp", "action": "allow",
        "established": "True"}


class FolderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def threads(self, *lines, header=HEADER):
        path = os.path.join(self.dir, "threads.csv")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join((header, *lines)) + "\n")
        return path

    def run_folder(self, flows=(), hosts=(), findings=(), unscanned=(), not_seen=(), **changes):
        """``hosts``: {address: priority}; ``changes`` replace top-level or summary values."""
        folder = os.path.join(self.dir, "run")
        os.makedirs(os.path.join(folder, "normalized"), exist_ok=True)
        res = {"schema_version": changes.get("schema_version", 1), "generated": "2026-01-01T00:00:00Z",
               "summary": {"vulnerability_data_available": changes.get("scan_data", True),
                           "scanner_ips": changes.get("scanner_ips", [])},
               "coverage": {"scanned_not_seen": list(not_seen), "active_servers_not_scanned":
                            [{"ip": ip, "services": [], "sessions": 1} for ip in unscanned]},
               "hosts": [{"host": ip, "hostname": "", "priority": p} for ip, p in dict(hosts).items()]}
        with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh)
        self._csv(folder, "flows.csv", FLOW, [{**FLOW, **f} for f in flows])
        self._csv(folder, "findings.csv", ["host_ip"], [{"host_ip": ip} for ip in findings])
        return folder

    @staticmethod
    def _csv(folder, name, fields, rows):
        with open(os.path.join(folder, "normalized", name), "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, list(fields))
            writer.writeheader()
            writer.writerows(rows)
