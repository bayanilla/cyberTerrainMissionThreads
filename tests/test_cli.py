import contextlib
import io
import json
import os

from missionthreads.__main__ import main

from .helpers import FolderTest

SAMPLE = os.path.join(os.path.dirname(__file__), os.pardir, "sample")


class CliTest(FolderTest):
    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*args, "-o", os.path.join(self.dir, "out")])
        return code, err.getvalue()

    def read(self, name):
        with open(os.path.join(self.dir, "out", name), encoding="utf-8") as fh:
            return fh.read()

    def test_sample_end_to_end(self):
        code, _ = self.call(os.path.join(SAMPLE, "scout_run"), os.path.join(SAMPLE, "mission_threads.csv"))
        self.assertEqual(code, 0)
        rows = json.loads(self.read("mission_terrain.json"))["terrain"]
        self.assertEqual([r["asset"] for r in rows],
                         ["10.10.0.53", "10.10.1.10", "10.10.1.20", "10.10.2.20", "10.10.0.10", "10.10.2.23",
                          "10.10.2.30", "10.10.2.31"])
        self.assertEqual((rows[0]["scan"], rows[0]["steps"]), ("not scanned", 2))

    def test_text_from_the_file_cannot_break_the_table_or_add_html(self):
        code, _ = self.call(self.run_folder(), self.threads("A|B <img src=x>,1,1,x,10.0.0.1,,"))
        self.assertEqual(code, 0)
        text = self.read("mission_terrain.md")
        self.assertIn(r"A\|B &lt;img src=x&gt;", text)
        self.assertNotIn("<img", text)

    def test_a_fixable_problem_is_one_line_and_writes_nothing(self):
        code, err = self.call(self.dir, self.threads("M,1,1,x,10.0.0.1,,"))
        self.assertEqual(code, 2)
        self.assertRegex(err, r"^error: Cannot read .*results\.json")
        self.assertFalse(os.path.exists(os.path.join(self.dir, "out")))
