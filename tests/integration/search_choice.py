# SPDX-License-Identifier: LGPL-2.1-or-later
"""Command search offers each choice of Compact Mode, and never changes the choice by itself."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import choose_compact, compact_choices, is_compact, search  # noqa: E402


def check_choice(name):
    saved = param("Mod/Blueslate").GetString("CompactMode", "")
    stored = "" if name == "Automatic" else name     # a default is stored as no value
    check(saved == stored, f"Saved: {saved!r}, not {stored!r}")
    ticked = [n for n, a in compact_choices().items() if a.isChecked()]
    check(ticked == [name], f"Ticked: {ticked}, not {name}")


def main():
    new_document()
    wait(800)
    choose_compact("Never")
    field = ribbon().findChild(QtWidgets.QLineEdit, "RibbonSearch")
    field.reload()
    rows = [field.model.item(i).text() for i in range(field.model.rowCount())]
    found = sorted(r for r in rows if r.startswith("Compact Mode"))
    wanted = [f"Compact Mode: {n}   (Blueslate)" for n in ("Always", "Automatic", "Never")]
    check(found == wanted, f"The search lists {found}")
    check_choice("Never")                      # listing them changes nothing

    for name in ("Always", "Never", "Automatic", "Never", "Never"):
        search("Compact Mode: " + name, [Qt.Key_Down, Qt.Key_Return])
        check_choice(name)
        check(is_compact() == (name == "Always"), f"{name}: the ribbon is {'compact' if is_compact() else 'wide'}")


run(main)
