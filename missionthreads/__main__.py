from __future__ import annotations

import argparse
import sys

from . import report, terrain, threads
from .errors import UserError
from .scout import ScoutRun


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m missionthreads",
                                 description="Rank the systems your missions depend on.")
    ap.add_argument("run", help="output folder of a finished Cyber Terrain Scout run")
    ap.add_argument("threads", help="mission threads CSV")
    ap.add_argument("-o", "--out", default="mission-out", help="folder for the results (default: %(default)s)")
    args = ap.parse_args(argv)
    try:
        needs = threads.read(args.threads)
        run = ScoutRun(args.run, {n.asset for n in needs})
        for path in report.write(terrain.rank(needs, run), run.generated, args.out):
            print(path)
    except UserError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
