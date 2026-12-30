from missionthreads import threads
from missionthreads.errors import UserError

from .helpers import FolderTest


class ReadTest(FolderTest):
    def test_group_members_are_each_others_fallback(self):
        needs = threads.read(self.threads("M,1,1,Serve,10.0.0.1,443/tcp,web", "M,1,1,Serve,10.0.0.2,443/tcp,web",
                                          "M,1,2,Serve,10.0.0.3,443/tcp,web"))
        self.assertEqual([n.fallbacks for n in needs], [("10.0.0.2",), ("10.0.0.1",), ()])

    def test_an_asset_is_not_its_own_fallback(self):
        needs = threads.read(self.threads("M,1,1,Serve,10.0.0.1,80/tcp,web", "M,1,1,Serve,10.0.0.1,443/tcp,web"))
        self.assertEqual([n.fallbacks for n in needs], [(), ()])

    def test_optional_columns_comments_and_blank_lines(self):
        path = self.threads("", "# a comment, with a comma", "M,1,1,Serve,10.0.0.1",
                            header="mission,priority,step,purpose,asset")
        self.assertEqual([(n.asset, n.service) for n in threads.read(path)], [("10.0.0.1", "")])

    def test_bad_rows_name_the_line_and_the_problem(self):
        good = "M,1,1,Serve,10.0.0.1,443/tcp,"
        for row, message in {
            "M,1,1,Serve,web01,443/tcp,": "not an IP address",
            "M,0,1,Serve,10.0.0.2,,": "'priority' must be",
            "M,1,x,Serve,10.0.0.2,,": "'step' must be",
            "M,1,1,,10.0.0.2,,": "'purpose' is empty",
            "M,1,1,Serve,10.0.0.2,443,": "must look like",
            "M,1,1,Serve,10.0.0.2,70000/tcp,": "must look like",
            "M,1,1,Serve, now,10.0.0.2,443/tcp,": "quote any value",
            "M,2,1,Serve,10.0.0.2,,": "has priority 2 here and 1 above",
            good: "repeats the need on line 2",
        }.items():
            with self.subTest(row), self.assertRaises(UserError) as caught:
                threads.read(self.threads(good, row))
            self.assertIn("line 3", str(caught.exception))
            self.assertIn(message, str(caught.exception))

    def test_bad_headers(self):
        for header, message in {"mission,priority,step,purpose": "is missing column(s): asset",
                                "mission,priority,step,purpose,asset,goup": "has unknown column(s): goup",
                                "mission,priority,step,purpose,asset,asset": "repeats column(s): asset"}.items():
            with self.subTest(header), self.assertRaisesRegex(UserError, message.replace("(", r"\(").replace(")", r"\)")):
                threads.read(self.threads("M,1,1,Serve,10.0.0.1", header=header))
