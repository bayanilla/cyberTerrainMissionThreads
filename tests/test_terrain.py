from missionthreads import terrain, threads
from missionthreads.scout import ScoutRun

from .helpers import FolderTest


class RankTest(FolderTest):
    def ranked(self, rows, **run):
        needs = threads.read(self.threads(*rows))
        return terrain.rank(needs, ScoutRun(self.run_folder(**run), {n.asset for n in needs}))

    def order(self, rows, **run):
        return [t.asset for t in self.ranked(rows, **run)]

    # In each test the asset that should come first has the later address, so address order cannot pass it.

    def test_mission_priority_outweighs_everything_known(self):
        self.assertEqual(self.order(["Low,2,1,x,10.0.0.1,,", "High,1,1,x,10.0.0.2,,"],
                                    hosts={"10.0.0.1": "P1", "10.0.0.2": "P4"}), ["10.0.0.2", "10.0.0.1"])

    def test_no_fallback_first(self):
        self.assertEqual(self.order(["M,1,1,x,10.0.0.1,,g", "M,1,1,x,10.0.0.2,,g", "M,1,2,x,10.0.0.3,,"]),
                         ["10.0.0.3", "10.0.0.1", "10.0.0.2"])

    def test_being_irreplaceable_only_in_a_lesser_mission_does_not_count(self):
        ranked = self.ranked(["M,1,1,x,10.0.0.1,,g", "M,1,1,x,10.0.0.2,,g", "Low,2,1,x,10.0.0.1,,"])
        self.assertFalse(ranked[0].irreplaceable)
        self.assertIn("Declared fallback: 10.0.0.2", ranked[0].reason)

    def test_more_steps_first(self):
        self.assertEqual(self.order(["M,1,1,x,10.0.0.1,,", "M,1,2,x,10.0.0.2,,", "M,1,3,x,10.0.0.2,,"]),
                         ["10.0.0.2", "10.0.0.1"])

    def test_blind_spot_breaks_a_tie_and_is_explained(self):
        ranked = self.ranked(["M,1,1,x,10.0.0.1,443/tcp,", "M,1,2,x,10.0.0.2,443/tcp,"], hosts={"10.0.0.1": "P1"},
                             unscanned=["10.0.0.2"], flows=[{"dst_ip": "10.0.0.1"}, {"dst_ip": "10.0.0.2"}])
        self.assertEqual([t.asset for t in ranked], ["10.0.0.2", "10.0.0.1"])
        self.assertIn("it was not scanned", ranked[0].reason)
        self.assertEqual(ranked[1].blind_spots, ())

    def test_a_declared_service_nobody_used_is_a_blind_spot(self):
        ranked = self.ranked(["M,1,1,x,10.0.0.1,443/tcp,"], hosts={"10.0.0.1": "P1"},
                             flows=[{"dst_ip": "10.0.0.1", "dst_port": "22"}])
        self.assertEqual(ranked[0].blind_spots, ("no completed session to 443/tcp was seen",))

    def test_scout_priority_breaks_the_last_tie(self):
        flows = [{"dst_ip": "10.0.0.1"}, {"dst_ip": "10.0.0.2"}]
        self.assertEqual(self.order(["M,1,1,x,10.0.0.1,,", "M,1,2,x,10.0.0.2,,"], flows=flows,
                                    hosts={"10.0.0.1": "P3", "10.0.0.2": "P1"}), ["10.0.0.2", "10.0.0.1"])
