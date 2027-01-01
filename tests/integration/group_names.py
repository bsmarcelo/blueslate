# SPDX-License-Identifier: LGPL-2.1-or-later
"""Groups have short names: no workbench in front, no "Features" behind, and no word missing in the middle.

Titles that FreeCAD translates lose only the workbench in front.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import shown_groups  # noqa: E402

PART_DESIGN = ["Helper", "Modeling", "Dress-Up", "Transformation"]    # FreeCAD doesn't translate these
NAMES = {
    "English": {"PartDesign": PART_DESIGN, "BIM": ["3D/BIM Tools", "3D Tools"], "Fem": ["Geometrical Analysis"]},
    "Portuguese (Brazilian)": {"PartDesign": PART_DESIGN, "BIM": ["Ferramentas 3D/BIM", "Ferramentas 3D"],
                               "Fem": ["Recursos de análise geométrica"], "TechDraw": ["Páginas TechDraw"]},
    "German": {"PartDesign": PART_DESIGN, "TechDraw": ["Seiten", "Dateizugriff"]},
}[OPTIONS.get("language", "English")]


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
