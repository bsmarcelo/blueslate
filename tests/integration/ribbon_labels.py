# SPDX-License-Identifier: LGPL-2.1-or-later
"""Labels on the large buttons are whole, with the tails of g and p, at every icon size and with larger text."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import open_box, press  # noqa: E402


def text_rows(button):
    """How many rows of pixels the text takes: those that differ without it."""
    text = button.text()
    image = button.grab().toImage()
    button.setText("\n".join(" " for _ in text.split("\n")))
    empty = button.grab().toImage()
    button.setText(text)
    return sum(any(image.pixel(x, y) != empty.pixel(x, y) for x in range(image.width()))
               for y in range(image.height()))


def check_whole(buttons, where):
    """No label gets more rows when its button has room to spare."""
    found = [b for b in buttons if b.isVisible() and "\n" in b.text()]
    check(found, f"{where}: no label with two lines")
    for b in found:
        text, height = b.text(), b.height()
        b.setText("gypj\ngypj")                # the tallest letters, also where the real label has none
        rows = text_rows(b)
        b.setFixedHeight(height + 30)
        whole = text_rows(b)
        b.setFixedHeight(height)
        b.setText(text)
        check(rows == whole, f"{where}: {text!r} shows {rows} of {whole} rows of its text")


def large():
    return ribbon().findChildren(QtWidgets.QToolButton, "RibbonLarge")


def main():
    new_document()
    for size in (16, 32, 48, 24):
        param("General").SetInt("ToolbarIconSize", size)
        mw().setIconSize(QtCore.QSize(size, size))
        wait(800)
        for name in ("Assembly", "CAM") if size == 24 else ("Assembly",):
            workbench(name + "Workbench")
            wait(800)
            shot(f"{name}-{size}")
            check_whole(large(), f"{name}, icons of {size} px")
        title = next(w for w in ribbon().findChildren(QtWidgets.QLabel, "RibbonGroupLabel") if w.isVisible())
        check(title.height() >= title.fontMetrics().height(), f"Icons of {size} px: the name of a group is cut")
    workbench("PartDesignWorkbench")
    new_part()
    check_whole(open_box().findChildren(QtWidgets.QToolButton), "The shortcut box")
    press(Qt.Key_Escape)


run(main)
