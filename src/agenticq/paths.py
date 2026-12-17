"""Where agenticq's files are: the repository (or an install of it) holding di/agenticq and ui/.

AGENTICQ_HOME names it; else it is found from this package, which lives at <home>/src/agenticq.
"""

from __future__ import annotations

import os
from pathlib import Path


def home() -> Path:
    h = os.environ.get("AGENTICQ_HOME")
    if h:
        return Path(h).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def ui() -> Path:
    return home() / "ui"


def module() -> Path:
    """the q module, di/agenticq"""
    return home() / "di" / "agenticq"


def qsp_home() -> Path | None:
    """the repository holding di/qsp, as bin/path.q finds it: QSPROOT, beside di.agenticq, or qsp-mod beside this one"""
    for c in (os.environ.get("QSPROOT"), home(), home().parent / "qsp-mod"):
        if c and (Path(c) / "di" / "qsp" / "init.q").exists():
            return Path(c).resolve()
    return None
