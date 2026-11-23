"""The tests of the scripts of tez/sim. They need no simulation, no PX4 and no hardware: Gazebo and PX4 are played
by the stand-ins in sahte.py. Run them from any folder with the script next to this file; it uses the Python of
.venv-tez (it has pytest, and Gazebo's Python modules come from the system) and passes its arguments to pytest:

    ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/testler/calistir.sh
    ~/Desktop/Projects/Auto-Follow/Autopilot/tez/sim/testler/calistir.sh -k rota

Without the script, from the root of the repository:

    ~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python -m pytest tez/sim/testler

The scripts import each other by plain name, as they do when they run (Python finds them in their own folder).
"""

import os
import sys
from pathlib import Path

import pytest

# yon_paylas.py sends MAVLink 2 (the data of DEBUG_FLOAT_ARRAY exists only there) and sets this before pymavlink is
# imported; set here too, so that it does not depend on which test imports pymavlink first.
os.environ["MAVLINK20"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def pytest_configure(config: pytest.Config) -> None:
    """Gazebo's message modules (the protobuf of the system) warn about Python 3.14 when they are imported: not a
    matter of these tests, so the warnings are not shown."""
    for text in (r"Type google\.protobuf\.pyext", r"datetime\.datetime\.utcfromtimestamp"):
        config.addinivalue_line("filterwarnings", f"ignore:{text}:DeprecationWarning")
