# SPDX-License-Identifier: LGPL-2.1-or-later
"""Blueslate unzipped over 0.0.19, which started from InitGui.py and had its modules in the add-on's folder, and 0.0.19
unzipped over Blueslate. Only one of them starts, and the settings and the user's icons stay."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403

MINE = "/somewhere/my-icons"                    # the user's own setting from before Blueslate


def check_one_runs(new):
    old = sorted(n for n in sys.modules if n.startswith("blueslate_"))
    check(("freecad.Blueslate.start" in sys.modules, bool(old)) == (new, not new), f"Old modules loaded: {old}")
    bars = mw().findChildren(QtWidgets.QToolBar, "BlueslateRibbon")
    check(len(bars) == 1, f"There are {len(bars)} ribbons")
    wait_until(bars[0].isVisible, "the ribbon")
    entries = [a.text().replace("&", "") for a in blueslate_menu().actions()]
    check(entries == ["Ribbon", "Feature Tree", "Settings…"], f"The menu has {entries}")
    told = report().count("stays off")
    check(told == (0 if new else 1), f"Told {told} times that one stays off: {report()}")


def check_kept():
    check(theme() == "Blueslate Dark", f"The theme is {theme()!r}")
    ours = param("Mod/Blueslate")
    check(ours.GetString("ShortcutKey", "") == "W", f"The key of the shortcut box is {ours.GetString('ShortcutKey')!r}")
    check(not ours.GetBool("OnePanel", True), "One Panel at a Time is on again")
    check(ours.GetString("PreviousPath", "") == MINE, f"The user's icon folder is {ours.GetString('PreviousPath')!r}")
    icons = param("Bitmaps/ExternalTheme").GetString("Path", "")
    check(os.path.samefile(icons, os.path.join(ADDON, "Blueslate Dark", "icons")), f"The icon folder is {icons!r}")


def main():
    if PHASE == 1:
        check(os.path.isfile(os.path.join(ADDON, "blueslate_start.py")), "This isn't the old version")
        param("Bitmaps/ExternalTheme").SetString("Path", MINE)
        apply_theme("Blueslate Dark")
        param("Mod/Blueslate").SetString("ShortcutKey", "W")
        param("Mod/Blueslate").SetBool("OnePanel", False)
        wait_until(ribbon, "the ribbon")
        check_kept()
        return
    new = PHASE % 2 == 0
    check(os.path.isfile(os.path.join(ADDON, "blueslate_start.py")), "Unzipping doesn't remove the old files")
    check_one_runs(new)
    check_kept()
    new_part()
    row_of("Pad") if new else wait_until(feature_tree, "the feature tree")

    apply_theme("FreeCAD Dark")                # also runs the macro in the theme, which needs a module
    icons = param("Bitmaps/ExternalTheme").GetString("Path", "")
    check(icons == MINE, f"The user's icon folder wasn't given back: {icons!r}")
    wait_until(lambda: not ribbon() or not ribbon().isVisible(), "the ribbon to go")
    apply_theme("Blueslate Dark")
    check_one_runs(new)
    check_kept()


run(main)
