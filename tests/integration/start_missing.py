# SPDX-License-Identifier: LGPL-2.1-or-later
"""If a module is missing that everything needs, the Report view says so, and FreeCAD works without Blueslate. FreeCAD
itself hides a module that is missing while it starts an add-on."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def main():
    text = report()
    check(text.count("Blueslate could not start") == 1, f"The Report view says {text!r}")
    check("cannot import name 'prefs'" in text, f"The report doesn't show what is missing: {text!r}")
    check(not ribbon(), "There is a ribbon")
    new_part()
    check(by_class("Gui::TreePanel").isVisible(), "FreeCAD's tree is missing")


run(main)
