# SPDX-License-Identifier: LGPL-2.1-or-later
"""The selection toolbar offers the commands that work on what was clicked, and they act on it."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import bar, bar_commands, pick, run_button  # noqa: E402

import Part  # noqa: E402

V = App.Vector
FACE = ["PartDesign_NewSketch", "PartDesign_Pad", "PartDesign_Pocket", "Std_AlignToSelection", "Std_SetAppearance"]
FACE_WITH_HOLE = FACE[:3] + ["PartDesign_Hole"] + FACE[3:]
EDGES = ["PartDesign_Fillet", "PartDesign_Chamfer", "Std_Measure"]
PLANE = ["PartDesign_NewSketch", "Std_AlignToSelection", "Std_HideSelection"]
SKETCH = ["Sketcher_EditSketch", "PartDesign_Pad", "PartDesign_Pocket", "PartDesign_Revolution"]


def show():
    """The same view each time. A tool can turn or zoom it."""
    Gui.Selection.clearSelection()
    view().viewIsometric()
    wait(600)
    trigger("Std_ViewFitAll")
    wait(500)
    wait_still()


def pick_for(point, wanted, what, modifiers=Qt.NoModifier):
    pick(point, modifiers)
    wait(600)
    names = [(s.Object.Name, s.SubElementNames) for s in Gui.Selection.getSelectionEx()]
    check(bar_commands() == wanted, f"{what}: {bar_commands()} for {names}")
    return names


def finish():
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()
    wait(500)


def make(point, wanted, command, what, kind=None):
    """Click a point, run a command there, and return the feature it made."""
    show()
    doc = App.ActiveDocument
    old = {o.Name for o in doc.Objects}
    pick_for(point, wanted, what)
    run_button(command)
    check(QtWidgets.QApplication.activeModalWidget() is None, f"{what}: {command} asks something")
    new = [o for o in doc.Objects if o.Name not in old and o.isDerivedFrom(kind or command.replace("_", "::"))]
    check(len(new) == 1, f"{what}: {command} made {[o.Name for o in new]}")
    check(new[0].isValid(), f"{what}: {command} failed")
    check(bar() is None, f"{what}: the toolbar is still there")
    finish()
    return new[0]


def undo(feature):
    name = feature.Name
    for _ in range(3):                         # FreeCAD makes a sketch in more than one step
        if App.ActiveDocument.getObject(name):
            App.ActiveDocument.undo()
            wait(400)
    check(App.ActiveDocument.getObject(name) is None, f"Undo kept {name}")


def body_with_box(doc, name, x):
    body = doc.addObject("PartDesign::Body", name)
    box = body.newObject("PartDesign::AdditiveBox", "Box" + name)
    box.Length = box.Width = 40
    box.Height = 10
    box.Placement.Base = V(x, 0, 0)
    return body


def check_faces(doc, body):
    top = V(15, 15, 10)
    volume = body.Shape.Volume
    pad = make(top, FACE, "PartDesign_Pad", "a flat face")
    check(pad.Profile[0].Name == "BoxBody" and body.Shape.Volume > volume, f"Pad used {pad.Profile}")
    undo(pad)
    pocket = make(top, FACE, "PartDesign_Pocket", "a flat face")
    check(body.Shape.Volume < volume, "Pocket removed nothing")
    undo(pocket)
    sketch = make(top, FACE, "PartDesign_NewSketch", "a flat face", "Sketcher::SketchObject")
    check(sketch.AttachmentSupport[0][0].Name == "BoxBody", f"The sketch is on {sketch.AttachmentSupport}")
    undo(sketch)

    show()
    pick_for(top, FACE, "a flat face")
    run_button("Std_AlignToSelection")
    wait_still()
    facing = view().getViewDirection()
    check(abs(facing.z) > 0.999, f"Normal To looks along {facing}")
    show()
    pick_for(top, FACE, "a flat face")
    run_button("Std_SetAppearance")
    check(Gui.Control.activeDialog(), "Appearance did not open")
    finish()


def check_edges(doc):
    show()
    pick_for(V(20, 0, 10), EDGES, "an edge")
    names = pick_for(V(40, 20, 10), EDGES, "two edges", Qt.ControlModifier)
    check(len(names) == 1 and len(names[0][1]) == 2, f"Selected {names}")
    run_button("PartDesign_Fillet")
    fillet = doc.ActiveObject
    check(fillet.isDerivedFrom("PartDesign::Fillet") and fillet.isValid() and len(fillet.Base[1]) == 2,
          f"{fillet.Name}: {fillet.Base}")
    finish()
    undo(fillet)
    chamfer = make(V(20, 0, 10), EDGES, "PartDesign_Chamfer", "an edge")
    undo(chamfer)
    show()
    pick_for(V(15, 15, 10), FACE, "a flat face")
    pick_for(V(40, 20, 5), EDGES, "two faces", Qt.ControlModifier)
    run_button("Std_Measure")
    check(Gui.Control.activeDialog(), "Measure did not open")
    finish()


def check_other_bodies(doc, other):
    """FreeCAD refuses to work on a body that isn't active, so the toolbar makes it active."""
    for active in (doc.Body, None):
        view().setActiveObject("pdbody", active)
        pad = make(V(75, 15, 10), FACE, "PartDesign_Pad", f"a body, with {active and active.Name} active")
        check(pad.getParentGeoFeatureGroup() == other, "The pad is in another body")
        undo(pad)
    show()
    pick_for(V(20, 0, 10), EDGES, "an edge")
    pick_for(V(80, 0, 10), ["Std_Measure"], "edges of two bodies", Qt.ControlModifier)
    show()
    pick_for(V(15, 75, 10), ["Std_AlignToSelection", "Std_SetAppearance"], "a face without a body")
    pick_for(V(20, 60, 10), ["Std_Measure"], "an edge without a body")
    show()
    pick_for(V(0, 60, 10), [], "a corner")


def check_in_part():
    """A body inside a part is found through the part."""
    doc = new_document("Inside")
    part = doc.addObject("App::Part", "Holder")
    part.addObject(body_with_box(doc, "Body", 0))
    body_with_box(doc, "Loose", 60)
    part.Placement.Base = V(0, 0, 20)
    doc.recompute()
    pad = make(V(15, 15, 30), FACE, "PartDesign_Pad", "a body in a part")
    check(pad.getParentGeoFeatureGroup() == doc.Body, "The pad is in another body")
    App.closeDocument(doc.Name)
    wait(400)


def check_sketches_and_planes():
    doc = new_document("Flat")
    body = doc.addObject("PartDesign::Body", "Body")
    corners = [V(10, 10, 0), V(30, 10, 0), V(30, 30, 0), V(10, 30, 0)]
    square = [Part.LineSegment(a, b) for a, b in zip(corners, corners[1:] + corners[:1], strict=True)]
    sketch = add_sketch(body, "Square", square)
    doc.recompute()
    empty = [c for c in SKETCH if c != "PartDesign_Pocket"]
    for point, what in ((V(20, 10, 0), "a line of a sketch"), (V(10, 10, 0), "a corner of a sketch"),
                        (V(15, 15, 0), "a region of a sketch")):
        for command in ("PartDesign_Pad", "PartDesign_Revolution"):
            made = make(point, empty, command, what)
            check(made.Profile[0] == sketch, f"{what}: {command} used {made.Profile}")
            undo(made)
            sketch.Visibility = True
    show()
    pick_for(V(20, 10, 0), empty, "a line of a sketch")
    run_button("Sketcher_EditSketch")
    editing = Gui.ActiveDocument.getInEdit()
    check(editing and editing.Object == sketch, "Edit Sketch did not open the sketch")
    finish()

    box = body.newObject("PartDesign::AdditiveBox", "Box")
    box.Length = box.Width = 40
    box.Height = 10
    sketch.AttachmentOffset = App.Placement(V(0, 0, 10), App.Rotation())
    plane = body.newObject("PartDesign::Plane", "DatumPlane")
    plane.AttachmentSupport = [(next(f for f in body.Origin.OriginFeatures if f.Role == "XY_Plane"), "")]
    plane.MapMode = "FlatFace"
    plane.AttachmentOffset = App.Placement(V(0, 0, 60), App.Rotation())
    doc.recompute()
    pocket = make(V(20, 10, 10), SKETCH, "PartDesign_Pocket", "a sketch on a solid")
    check(pocket.Shape.Volume < 16000 - 1, "Pocket removed nothing")
    undo(pocket)
    sketch.Visibility = False
    on_plane = make(V(20, 20, 60), PLANE, "PartDesign_NewSketch", "a plane", "Sketcher::SketchObject")
    check(on_plane.AttachmentSupport[0][0] == plane, f"The sketch is on {on_plane.AttachmentSupport}")
    undo(on_plane)
    show()
    pick_for(V(20, 20, 60), PLANE, "a plane")
    run_button("Std_HideSelection")
    check(not plane.Visibility, "Hide left the plane")
    App.closeDocument(doc.Name)
    wait(400)


def solids():
    doc = new_document()
    body = body_with_box(doc, "Body", 0)
    other = body_with_box(doc, "Other", 60)
    plain = doc.addObject("Part::Box", "Plain")
    plain.Length = plain.Width = 40
    plain.Placement.Base = V(0, 60, 0)
    doc.recompute()
    check_faces(doc, body)
    check_edges(doc)
    check_other_bodies(doc, other)
    App.closeDocument(doc.Name)
    wait(400)
    check_in_part()


def holed():
    doc = new_document("Holed")
    body = body_with_box(doc, "Body", 0)
    hole = body.newObject("PartDesign::SubtractiveCylinder", "Hole")
    hole.Radius, hole.Height, hole.Placement.Base = 5, 30, V(20, 20, -5)
    doc.recompute()
    drilled = make(V(5, 5, 10), FACE_WITH_HOLE, "PartDesign_Hole", "a face with a hole")
    check(drilled.Profile[0] == hole, f"Hole used {drilled.Profile}")
    undo(drilled)
    post = body.newObject("PartDesign::AdditiveCylinder", "Post")
    post.Radius, post.Height, post.Placement.Base = 8, 30, V(20, 20, 0)
    doc.recompute()
    side = 8 / 2 ** 0.5
    show()
    pick_for(V(20 + side, 20 - side, 25), EDGES, "a round face")


def main():
    if OPTIONS["part"] == "solids":
        solids()
    else:
        check_sketches_and_planes()
        holed()


run(main)
