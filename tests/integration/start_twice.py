# SPDX-License-Identifier: LGPL-2.1-or-later
"""With 0.0.19 in another folder, for example one that the user renamed, only that one starts, and the Report view says
which folder to delete."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def main():
    check("blueslate_start" in sys.modules, "The older version has not started")
    check("freecad.Blueslate.start" not in sys.modules, "The newer version has started as well")
    lines = [line for line in report().splitlines() if "stays off" in line]
    check(len(lines) == 1, f"The Report view says {report()!r}")
    old = os.path.dirname(sys.modules["blueslate_start"].__file__)
    check(f"delete {old} and" in lines[0] and ADDON in lines[0], f"The folders are not named: {lines[0]!r}")
    wait_until(ribbon, "the ribbon")
    check(len(mw().findChildren(QtWidgets.QToolBar, "BlueslateRibbon")) == 1, "There are two ribbons")


run(main)
