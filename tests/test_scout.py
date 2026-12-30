import os

from missionthreads.errors import UserError
from missionthreads.scout import (NO_TELEMETRY, NOT_OBSERVED, NOT_SCANNED, OBSERVED, SCAN_UNKNOWN, SCANNED,
                                  ScoutRun, Use)

from .helpers import FolderTest

A = "10.0.0.1"


class ScoutRunTest(FolderTest):
    def test_only_completed_sessions_from_other_hosts_count(self):
        run = ScoutRun(self.run_folder(scanner_ips=["10.0.0.99"], flows=[
            {"dst_ip": A}, {"dst_ip": A}, {"dst_ip": A, "src_ip": "10.0.9.8"},
            {"dst_ip": A, "dst_port": "22"},
            {"dst_ip": A, "action": "deny", "established": "False"},
            {"dst_ip": A, "established": "False"},
            {"dst_ip": A, "src_ip": A}, {"dst_ip": A, "src_ip": "10.0.0.99"}]), {A})
        self.assertEqual(run.use(A, "443/tcp"), Use(OBSERVED, 3, 2))
        self.assertEqual(run.use(A), Use(OBSERVED, 4, 2))

    def test_unused_service_differs_from_unseen_host(self):
        run = ScoutRun(self.run_folder(flows=[{"src_ip": A, "dst_ip": "10.0.0.5"}]), {A, "10.0.0.2"})
        self.assertEqual(run.use(A, "443/tcp").status, NOT_OBSERVED)
        self.assertEqual(run.use("10.0.0.2", "443/tcp").status, NO_TELEMETRY)

    def test_scan_status(self):
        run = ScoutRun(self.run_folder(hosts={A: "P2"}, findings=["10.0.0.2"], not_seen=["10.0.0.3"],
                                       unscanned=["10.0.0.4"]), {A})
        self.assertEqual([run.scan(f"10.0.0.{i}") for i in range(1, 6)],
                         [SCANNED, SCANNED, SCANNED, NOT_SCANNED, SCAN_UNKNOWN])

    def test_a_telemetry_only_run_scanned_nothing(self):
        run = ScoutRun(self.run_folder(hosts={A: None}, scan_data=False), {A})
        self.assertEqual((run.scan(A), run.priority(A)), (NOT_SCANNED, ""))

    def test_missing_flows_says_how_to_get_them(self):
        folder = self.run_folder()
        os.remove(os.path.join(folder, "normalized", "flows.csv"))
        with self.assertRaisesRegex(UserError, "full copies"):
            ScoutRun(folder, {A})

    def test_other_results_versions_are_refused(self):
        with self.assertRaisesRegex(UserError, "version 2"):
            ScoutRun(self.run_folder(schema_version=2), {A})
