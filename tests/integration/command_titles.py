# SPDX-License-Identifier: LGPL-2.1-or-later
"""The titles of commands are read once, and again after another workbench was activated or the language changed."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import ribbon as blueslate_ribbon  # noqa: E402

PAD = "PartDesign_Pad"


def title():
    return blueslate_ribbon.command_title(PAD)


def language(name):
    Gui.setLocale(name)
    wait(1500)
    settle()


def main():
    new_document()
    english = title()
    check(english == "Pad", f"The title is {english!r}")

    action(PAD).setText("Marked")              # stands for any change of what FreeCAD calls it
    check(title() == english, "The title was read again")
    workbench("SketcherWorkbench")
    check(title() == "Marked", f"The title is still {title()!r} after another workbench was activated")
    action(PAD).setText(english)
    workbench("PartDesignWorkbench")
    check(title() == english, f"The title is {title()!r}")

    language("Portuguese (Brazilian)")
    translated = title()
    check(translated != english, "The title stayed English in Portuguese")
    language("English")
    check(title() == english, f"The title is {title()!r} back in English")


run(main)
