# SPDX-License-Identifier: LGPL-2.1-or-later
"""Closing a document in the middle of a zoom doesn't crash FreeCAD."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import zoom as blueslate_zoom  # noqa: E402

CLOSES = 60


def main():
    arrange_docked()
    param("Mod/Blueslate").SetInt("ZoomDuration", 400)   # the longest, so that every close is in the middle
    for i in range(CLOSES):
        doc = App.newDocument(f"Closing{i}")
        doc.addObject("Part::Box", "Box")
        doc.recompute()
        wait_until(lambda: Gui.ActiveDocument and port().isVisible() and port().width() > 200, "the 3D view")
        view().fitAll()
        wait(60)
        zoomer = blueslate_zoom._zoomer
        scroll(QtCore.QPointF(port().width() * 0.8, port().height() * 0.8), 120 if i % 4 < 2 else -120)
        wait(5 + i % 5 * 10)                   # at different moments of the animation
        check(zoomer.timer.isActive(), f"Close {i}: nothing was animating")
        by_window = i % 2                      # the view's close button, or the document closed directly
        if by_window:
            Gui.ActiveDocument.Modified = False    # or FreeCAD asks whether to save
            mw().findChild(QtWidgets.QMdiArea).activeSubWindow().close()
        else:
            App.closeDocument(doc.Name)
        left_running = zoomer.timer.isActive()
        # The timer may fire before Qt has deleted the view. FreeCAD segfaults if a scroll then reaches it.
        zoomer.advance(30)
        # closeDocument deletes the document before it returns. The close button does so a little later.
        check(by_window or not left_running, f"Close {i}: the animation went on after its document closed")
        wait(120)
        check(not zoomer.timer.isActive(), f"Close {i}: the animation is still running")
        check(not App.listDocuments(), f"Close {i}: the document is still open")


run(main)
