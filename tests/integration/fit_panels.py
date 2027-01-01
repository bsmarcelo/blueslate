# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fit All and window resizing keep the part in the middle of what a floating panel leaves free."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import spin  # noqa: E402


def panel_edge():
    """The right edge of the panel floating at the left, in the viewport's pixels."""
    panel = mw().findChild(QtWidgets.QTabWidget, "OverlayLeft")
    check(panel is not None and panel.isVisible(), "No panel floats at the left")
    return port().mapFromGlobal(panel.mapToGlobal(QtCore.QPoint(panel.width(), 0))).x()


def check_fit(when, body, whole=True):
    wait(900)
    wait_still()
    box = body.Shape.BoundBox
    edge = panel_edge()
    check(50 < edge < port().width() - 100, f"{when}: the panel ends at {edge} of {port().width()}")
    centre = screen_point(box.Center)
    free = QtCore.QPointF((edge + port().width()) / 2, port().height() / 2)
    off = centre - free
    check(abs(off.x()) <= 2 and abs(off.y()) <= 2,
          f"{when}: the part's centre is {off.x():.1f}, {off.y():.1f} px from the free area's")
    shot(when.replace(" ", "-"))
    if not whole:
        return
    corners = [screen_point(box.getPoint(i)) for i in range(8)]
    left, right = min(c.x() for c in corners), max(c.x() for c in corners)
    check(left > edge, f"{when}: the panel covers the part ({left:.0f} < {edge})")
    check(right < port().width(), f"{when}: the part leaves the view ({right:.0f} > {port().width()})")


def check_busy(body):
    """On a busy computer a resize can settle while the view still glides from the one before."""
    from freecad.Blueslate import panels as blueslate_panels
    resize_window(1400, 900)
    wait_still()
    mw().setGeometry(0, 0, 760, 900)
    wait_until(lambda: blueslate_panels._panels.glide, "the view to glide")
    mw().setGeometry(0, 0, 1400, 900)
    wait_for = QtCore.QElapsedTimer()
    wait_for.start()
    while port() not in blueslate_panels._panels.resizing and wait_for.elapsed() < 2000:
        QtWidgets.QApplication.processEvents()
    check(blueslate_panels._panels.glide, "The view stopped before the second resize")
    QtCore.QThread.msleep(300)                 # longer than a resize takes to settle
    check_fit("after a busy resize", body)


def check_interrupted(body):
    """A click or scroll while the view adjusts to a new size must not leave it halfway."""
    from freecad.Blueslate import panels as blueslate_panels
    panels = blueslate_panels._panels
    first, pos = port(), QtCore.QPoint(port().width() - 60, port().height() - 60)

    def close_another():
        """Opening a second document makes the first view small, and closing it gives the size back."""
        doc = new_document("Another")
        wait(900)
        App.closeDocument(doc.Name)
        wait_until(lambda: panels.settle.isActive() or panels.glide, "the first view to get its size back")

    def during_the_wait():
        check(not panels.glide, "The view moves already")

    def during_the_glide():
        wait_until(lambda: panels.glide, "the view to glide")
        wait(30)
        check(panels.glide, "The view does not glide any more")
    trigger("Std_ViewFitAll")
    wait_still()
    size = camera()["size"]
    for moment in (during_the_wait, during_the_glide):
        close_another()
        moment()
        QTest.mouseClick(first, Qt.LeftButton, Qt.NoModifier, pos)
        check_fit(f"after a click {moment.__name__}".replace("_", " "), body)
        check(abs(camera()["size"] / size - 1) < 0.01, f"{moment.__name__}: the zoom changed")
    close_another()
    during_the_glide()
    scroll(QtCore.QPointF((panel_edge() + first.width()) / 2, first.height() / 2), 120)
    check_fit("after a scroll during the glide", body)
    close_another()
    during_the_wait()

    def state():
        return camera(), view().getCameraOrientation().Q

    def after_step():
        now = state()
        wait(40)                               # so that the drag lasts longer than the wait and the glide
        check(state() == now, "The view moved by itself during a drag")
    check(spin(after_step), "The drag did not turn the view")
    view().viewIsometric()
    wait(600)
    trigger("Std_ViewFitAll")
    wait_still()


def check_empty(body):
    """A view without any height has nothing to fit the part into. It fits again once it has its size back."""
    viewer = port().parentWidget()
    for _ in range(2):
        before, text = camera(), view().getCamera()
        viewer.setMaximumHeight(0)
        wait(900)                              # longer than a resize takes to settle
        check(port().height() == 0 and port().isVisible(), f"The view is {port().width()}x{port().height()}")
        trigger("Std_ViewFitAll")
        wait(300)
        view().setCamera(text)                 # Fit All itself is free to change it here
        viewer.setMaximumHeight(16777215)
        check_fit("after a view without height", body)
        check(abs(camera()["size"] / before["size"] - 1) < 0.01, "The zoom changed in a view without height")


def main():
    doc = new_part()
    trigger("Blueslate_CollapsePanels")        # this is about the model beside open panels
    body = doc.getObject("Body")
    view().setCameraType("Orthographic")
    wait(1000)

    view().fitAll()                            # off-centre first, so that Fit All has work to do
    wait(300)
    trigger("Std_ViewFitAll")
    check_fit("after Fit All", body)

    resize_window(760, 900)
    check(mw().width() <= 760, f"The window is {mw().width()} px wide")
    check_fit("at 760 px", body)
    resize_window(1400, 900)
    check_fit("restored", body)
    check_busy(body)
    check_interrupted(body)
    check_empty(body)

    resize_window(700, 1050)
    check(port().height() > port().width(), f"The view is {port().width()}x{port().height()}, not tall")
    check_fit("in a tall view", body)
    trigger("Std_ViewFitAll")
    check_fit("after Fit All in a tall view", body)
    resize_window(1400, 900)
    check_fit("wide after tall", body)
    view().setCameraType("Perspective")
    trigger("Std_ViewFitAll")
    check_fit("in perspective", body)
    resize_window(700, 1050)
    # FreeCAD's own Fit All shows the part a little larger than the view's shorter side in perspective
    check_fit("in perspective in a tall view", body, whole=False)


run(main)
