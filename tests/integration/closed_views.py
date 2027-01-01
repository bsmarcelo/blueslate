# SPDX-License-Identifier: LGPL-2.1-or-later
"""The view of a closed document is forgotten, however often documents are opened and closed."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import panels as blueslate_panels  # noqa: E402
from freecad.Blueslate import selection as blueslate_selection  # noqa: E402
from freecad.Blueslate import zoom as blueslate_zoom  # noqa: E402


def watchers():
    return {"zoom": blueslate_zoom._zoomer, "selection": blueslate_selection._toolbar,
            "panels": blueslate_panels._panels}


def check_views(when):
    for name, watcher in watchers().items():
        # a busy computer deletes the view a little later
        wait_until(lambda w=watcher: len(w.views.ports) == len(App.listDocuments()),
                   f"{name} to watch as many views as there are documents, {when}", 5)
        check(not App.listDocuments() or port() in watcher.views.ports, f"{when}: {name} doesn't watch the open view")


def main():
    arrange_docked()
    new_document("Stays")
    wait(500)
    check_views("one document")
    for i in range(6):
        doc = new_document(f"Closing{i}")
        wait(300)
        check_views(f"opened {i}")
        if i % 2:                              # the view's close button, or the document closed directly
            Gui.ActiveDocument.Modified = False    # or FreeCAD asks whether to save
            mw().findChild(QtWidgets.QMdiArea).activeSubWindow().close()
        else:
            App.closeDocument(doc.Name)
        wait(500)
        check(len(App.listDocuments()) == 1, f"Document {i} is still open")
        check_views(f"closed {i}")
    App.closeDocument("Stays")
    wait(500)
    check_views("closed the last one")


run(main)
