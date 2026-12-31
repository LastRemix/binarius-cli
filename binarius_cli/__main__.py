"""Start from the installed client directory, never the working directory."""

import sys
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("Binarius CLI requires Python 3.10 or newer")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from binarius_cli.main import entry

sys.exit(entry())
