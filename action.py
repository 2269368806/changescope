"""Run the action's own copy, independent of the checkout and PYTHONPATH."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from changescope.cli import main  # noqa: E402

raise SystemExit(main(["check", *sys.argv[1:]]))
