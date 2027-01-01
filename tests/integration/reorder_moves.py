# SPDX-License-Identifier: LGPL-2.1-or-later
"""Moving a feature keeps the model as it was meant, or changes nothing and says why."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import block, differences, extent, order, snapshot  # noqa: E402

from freecad.Blueslate import reorder as reorder  # noqa: E402
import Part  # noqa: E402

V = App.Vector


def moves(doc, name, after, wanted):
    """Move a feature. One undo and one redo must give both states exactly."""
    before, steps = snapshot(doc), doc.UndoCount
    reason = reorder.move(doc.getObject(name), after and doc.getObject(after))
    check(reason is None, f"{name} behind {after} was refused: {reason}")
    check(order(doc.Body) == wanted, f"{name} behind {after} gives {order(doc.Body)}")
    check(doc.UndoCount == steps + 1, f"{name}: {doc.UndoCount - steps} undo steps")
    check(all(o.isValid() for o in doc.Objects), f"{name}: something failed")
    check(doc.recompute() >= 0 and all(o.isValid() for o in doc.Objects), f"{name}: failed on recompute")
    active = reorder.active(doc.Body)
    check(active and active[-1] == doc.Body.Tip, f"{name}: the tip is {doc.Body.Tip.Name}")
    after_move = snapshot(doc)
    doc.undo()
    check(not differences(before, snapshot(doc)), f"{name}: undo left {differences(before, snapshot(doc))}")
    doc.redo()
    check(not differences(after_move, snapshot(doc)), f"{name}: redo gave {differences(after_move, snapshot(doc))}")


def refuses(doc, name, after, *words):
    before, steps = snapshot(doc), doc.UndoCount
    reason = reorder.move(doc.getObject(name), after and doc.getObject(after))
    check(reason and all(w in reason for w in words), f"{name} behind {after}: {reason!r} does not name {words}")
    check(not differences(before, snapshot(doc)), f"{name}: refused, but {differences(before, snapshot(doc))}")
    check(doc.UndoCount == steps, f"{name}: refused, but there is something to undo")


def edge_of(fillet):
    return [round(c, 4) for n in fillet.Base[1] for v in fillet.Base[0].Shape.getElement(n).Vertexes for c in v.Point]


def check_block():
    doc = block()
    body = doc.Body
    volume, box = body.Shape.Volume, extent(body.Shape)[3:]

    def unchanged(what):
        check(abs(body.Shape.Volume - volume) < 1e-3 and extent(body.Shape)[3:] == box,
              f"{what}: the volume went from {volume} to {body.Shape.Volume}")
    moves(doc, "PocketB", "Pad", ["Pad", "PocketB", "PocketA", "Corner", "Rim"])
    unchanged("swapped pockets")
    names = [o.Name for o in body.Group]
    check(names.index("SketchB") == names.index("PocketB") - 1, f"The sketch did not come along: {names}")
    # a fillet of the block's own corner can go before the pockets, and keeps its edge
    corner = edge_of(doc.Corner)
    moves(doc, "Corner", "Pad", ["Pad", "Corner", "PocketB", "PocketA", "Rim"])
    unchanged("the corner's fillet")
    check(edge_of(doc.Corner) == corner, f"The fillet uses {edge_of(doc.Corner)}, not {corner}")
    # the tip, away from the end and to the end
    refuses(doc, "Rim", "Corner", "Rim", "PocketA", "edge")
    refuses(doc, "PocketA", "Rim", "Rim", "PocketA", "edge")
    refuses(doc, "Pad", "Corner", "Corner", "first")
    refuses(doc, "PocketB", None, "PocketB", "first")
    moves(doc, "PocketB", "Rim", ["Pad", "Corner", "PocketA", "Rim", "PocketB"])
    unchanged("a pocket behind the tip")
    check(body.Tip == doc.PocketB and doc.PocketB.Visibility and not doc.Rim.Visibility, "The new tip is not shown")
    moves(doc, "PocketB", "PocketA", ["Pad", "Corner", "PocketA", "PocketB", "Rim"])
    check(body.Tip == doc.Rim and doc.Rim.Visibility and not doc.PocketB.Visibility, "The old tip is not shown again")
    unchanged("the tip moved up")

    # rolled back: what is behind the bar stays there
    from freecad.Blueslate import tree_actions as blueslate_tree_actions
    blueslate_tree_actions.roll_to(body, doc.PocketB)
    refuses(doc, "Rim", "Pad", "rollback bar")
    refuses(doc, "PocketA", "Rim", "rollback bar")
    moves(doc, "PocketB", "Pad", ["Pad", "PocketB", "Corner", "PocketA", "Rim"])
    check(body.Tip == doc.PocketA and doc.Rim.isValid(), f"Rolled back, the tip is {body.Tip.Name}")
    blueslate_tree_actions.roll_to(body, doc.Rim)
    unchanged("moved while rolled back")
    App.closeDocument(doc.Name)
    wait(300)


def check_links():
    """What a feature needs, directly or not, keeps its place."""
    doc = block("Links")
    body = doc.Body
    # a sketch on the bottom of pocket A
    floor = next(i for i, f in enumerate(doc.PocketA.Shape.Faces, 1)
                 if f.Surface.TypeId == "Part::GeomPlane" and f.Area < 100 and abs(f.CenterOfMass.x + 15) < 1e-3)
    sketch = body.newObject("Sketcher::SketchObject", "OnFloor")
    sketch.AttachmentSupport, sketch.MapMode = [(doc.PocketA, f"Face{floor}")], "FlatFace"
    sketch.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 1))
    doc.recompute()
    pin = body.newObject("PartDesign::Pad", "Pin")
    pin.Profile, pin.Length = sketch, 2
    doc.recompute()
    pattern = body.newObject("PartDesign::Mirrored", "Mirror")
    plane = next(f for f in body.Origin.OriginFeatures if f.Role == "XZ_Plane")
    pattern.Originals, pattern.MirrorPlane = [doc.PocketB], (plane, [""])
    body.Tip = pattern
    doc.recompute()
    # a second feature with the sketch of pocket B, and a length from a formula
    twin = body.newObject("PartDesign::Pocket", "Twin")
    twin.Profile, twin.Length, twin.Reversed = doc.SketchB, 6, True
    twin.setExpression("Length", "Pin.Length * 3")
    doc.recompute()
    check(all(o.isValid() for o in doc.Objects), f"Did not build: {[o.Name for o in doc.Objects if not o.isValid()]}")
    doc.clearUndos()
    refuses(doc, "Pin", "Pad", "Pin", "PocketA", "OnFloor")
    refuses(doc, "PocketB", "Mirror", "Mirror", "PocketB")
    refuses(doc, "Twin", "PocketB", "Twin", "Pin")
    moves(doc, "Twin", "Pin", ["Pad", "PocketA", "PocketB", "Corner", "Rim", "Pin", "Twin", "Mirror"])
    check(doc.Twin.Profile[0] == doc.PocketB.Profile[0] == doc.SketchB and doc.SketchB.isValid(), "The shared sketch")
    moves(doc, "PocketB", "Pad", ["Pad", "PocketB", "PocketA", "Corner", "Rim", "Pin", "Twin", "Mirror"])
    App.closeDocument(doc.Name)
    wait(300)


def check_unsafe():
    """Whatever goes wrong in the middle, nothing is left behind."""
    doc = block("Unsafe")
    original = reorder.Check.steps
    reorder.Check.steps = lambda *_: iter(())      # as if the check before had missed it
    try:
        refuses(doc, "Rim", "Pad", "Rim")
        refuses(doc, "PocketA", "Rim", "Rim")
    finally:
        reorder.Check.steps = original
    relink = reorder.relink

    def wrong(feature, base, edges):           # another edge, on which the fillet works as well
        if feature is not doc.Corner:
            return relink(feature, base, edges)
        other = next(i for i, e in enumerate(base.Shape.Edges, 1) if abs(e.BoundBox.ZLength - 10) < 1e-6
                     and not reorder.same(edges[0], e))
        feature.Base = (base, [f"Edge{other}"])
    reorder.relink = wrong
    try:
        refuses(doc, "Corner", "Pad", "Corner", "edge")
    finally:
        reorder.relink = relink

    def crash(*_):
        raise ValueError("broken on purpose")
    reorder.relink = crash
    try:
        refuses(doc, "Corner", "Pad", "broken on purpose")
    finally:
        reorder.relink = relink
    Gui.ActiveDocument.setEdit(doc.PocketA)
    wait_until(lambda: Gui.Control.activeDialog(), "the pocket's panel")
    check("Close" in (reorder.refusal(doc.PocketB, doc.Pad) or ""), "Moves while a tool is open")
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()
    wait(500)
    doc.Rim.Radius = 500
    doc.recompute()
    refuses(doc, "PocketB", "Pad", "Rim", "error")
    App.closeDocument(doc.Name)
    wait(300)


def check_others():
    """What else points to the body: it must keep its face, and stay where it is."""
    def flat(z, area):
        return next(f"Face{i}" for i, f in enumerate(doc.PocketB.Shape.Faces, 1)
                    if f.Surface.TypeId == "Part::GeomPlane" and f.CenterOfMass.z < z
                    and abs(f.normalAt(0, 0).z) > 0.9 and area[0] < f.Area < area[1])
    doc = block("Others")
    marker = doc.addObject("App::FeaturePython", "Marker")
    marker.addProperty("App::PropertyLinkSub", "Mark")
    marker.Mark = (doc.PocketB, [flat(9, (70, 90))])      # the floor of pocket A, which pocket B won't have
    doc.recompute()
    refuses(doc, "PocketB", "Pad", "Marker", "PocketB")
    doc.removeObject("Marker")
    centre = doc.Body.newObject("Sketcher::SketchObject", "Centre")
    centre.AttachmentSupport, centre.MapMode = [(doc.PocketB, flat(0.1, (2000, 2400)))], "InertialCS"
    doc.recompute()
    check(centre.isValid() and abs(centre.Placement.Base.x) > 0.01, f"The centre is at {centre.Placement}")
    refuses(doc, "PocketB", "Pad", "Centre", "another place")
    App.closeDocument(doc.Name)
    wait(300)


def by_command(doc, names, behind):
    """FreeCAD's own command, answered as a user would."""
    def answer():
        dialog = QtWidgets.QApplication.activeModalWidget()
        if isinstance(dialog, QtWidgets.QInputDialog):
            dialog.setTextValue(behind)
            QtCore.QTimer.singleShot(300, answer)
            dialog.accept()
        elif isinstance(dialog, QtWidgets.QMessageBox):
            dialog.button(QtWidgets.QMessageBox.Yes).click()
    Gui.Selection.clearSelection()
    for n in names:
        Gui.Selection.addSelection(doc.Name, "Body", n + ".")
    wait(300)
    QtCore.QTimer.singleShot(300, answer)
    Gui.runCommand("PartDesign_MoveFeatureInTree")
    wait(800)
    doc.recompute()


def check_same_as_command():
    for name, sketch, behind in (("PocketB", "SketchB", "Pad"), ("PocketB", "SketchB", "Rim")):
        ours, theirs = block("Ours"), None
        reason = reorder.move(ours.getObject(name), ours.getObject(behind))
        check(reason is None, f"{name} behind {behind}: {reason}")
        mine = snapshot(ours)
        App.closeDocument(ours.Name)
        theirs = block("Ours")
        by_command(theirs, [sketch, name], behind)
        found = differences(mine, snapshot(theirs))
        if behind == "Rim":                    # FreeCAD's command leaves showing the new tip to the user
            found = [d for d in found if ".visible" not in d]
        check(not found, f"{name} behind {behind} differs from FreeCAD's command: {found}")
        App.closeDocument(theirs.Name)
        wait(300)


def main():
    check_block()
    check_links()
    check_unsafe()
    check_others()
    check_same_as_command()


run(main)
