# SPDX-License-Identifier: LGPL-2.1-or-later
"""Groups have short names: no workbench in front, no "Features" behind, and no word missing in the middle."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import shown_groups  # noqa: E402

NAMES = {"PartDesign": ["Helper", "Modeling", "Dress-Up", "Transformation"],
         "BIM": ["3D/BIM Tools", "3D Tools"],
         "Fem": ["Geometrical Analysis"]}


def main():
    new_document()
    for name, wanted in NAMES.items():
        workbench(name + "Workbench")
        wait(800)
        shot(name)
        shown = [g.title for g in shown_groups()]
        missing = [w for w in wanted if w not in shown]
        check(not missing, f"{name} has no group {missing}, but {shown}")
        check(len(set(shown)) == len(shown), f"{name} has two groups with one name: {shown}")


run(main)
