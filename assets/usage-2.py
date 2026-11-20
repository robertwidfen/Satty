#!/usr/bin/env python3
"""Demo recorded with assets/recorder.py on 2026-11-21 14:39.

Replay: .venv/bin/python assets/usage.py [--offset DX DY] [--speed F] [--max-pause S] [--delay S]
Edit freely: remove mistakes, adjust waits, coordinates or texts; see replay.py.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import *  # noqa: E402,F403

origin(527, 254)  # Satty window when recording

click(786, 640)
move([(0.00, 786, 640), (0.20, 774, 668)])
drag([(0.00, 774, 668), (0.20, 772, 699)])
move([(0.00, 772, 699), (0.20, 775, 672)])
drag([(0.00, 775, 672), (0.20, 778, 648)])
move([(0.00, 778, 648), (0.20, 812, 633)])
drag([(0.00, 812, 633), (0.20, 914, 638)])
move([(0.00, 914, 638), (0.20, 816, 633)])
drag([(0.00, 816, 633), (0.20, 721, 637)])
