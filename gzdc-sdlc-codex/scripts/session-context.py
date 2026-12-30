#!/usr/bin/env python3
"""Thin SessionStart hook entrypoint delegating to `.pyc`-cached `_session_ctx_core`."""

import os
import sys

if __file__ and os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _session_ctx_core import main

if __name__ == "__main__":
    main()
