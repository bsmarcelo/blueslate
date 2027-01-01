# SPDX-License-Identifier: LGPL-2.1-or-later
"""Move a feature to another place in its body. The feature tree does the dragging.

This changes the user's model, so it refuses what it isn't sure about. refusal() finds out, without changing anything,
whether a feature would come before something it needs. move() then works in one transaction, and undoes everything
unless each reference in the document still means the same face, edge or point, and nothing fails that worked before.
FreeCAD only compares names there, which can lose an edge or take another one.
"""
import re

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

import blueslate_prefs as prefs

CLOSE = 1e-4                                   # mm
CUTS = ("PartDesign::Pocket", "PartDesign::Groove", "PartDesign::Hole")


class Refused(Exception):
    """The move isn't possible. The text says why."""


def wanted():
    return prefs.read("ReorderFeatures")


# the body --------------------------------------------------------------------
def body_of(obj):
    return next((b for b in obj.InList if b.isDerivedFrom("PartDesign::Body") and obj in b.Group), None)


def solids(body):
    """The features that build on each other, in order."""
    inside = {t for o in body.Group if o.isDerivedFrom("PartDesign::MultiTransform") for t in o.Transformations}
    return [o for o in body.Group if o.isDerivedFrom("PartDesign::Feature") and o not in inside
            and not o.isDerivedFrom("PartDesign::SubShapeBinder")]


def active(body):
    """Those before the rollback bar."""
    found = solids(body)
    return found[:found.index(body.Tip) + 1] if body.Tip in found else []


def is_dress_up(obj):
    return obj.isDerivedFrom("PartDesign::DressUp")


def links(obj, prop):
    """The (object, names) pairs in a link property."""
    if "Link" not in obj.getTypeIdOfProperty(prop):
        return []
    try:
        value = getattr(obj, prop)
    except Exception:
        return []
    if isinstance(value, tuple) and len(value) == 2 and hasattr(value[0], "Name"):
        value = [value]
    found = []
    for v in value if isinstance(value, (list, tuple)) else [value]:
        if hasattr(v, "Name") and hasattr(v, "TypeId"):
            found.append((v, []))
        elif isinstance(v, tuple) and len(v) == 2 and hasattr(v[0], "Name"):
            found.append((v[0], [v[1]] if isinstance(v[1], str) else list(v[1])))
    return found


def needs(obj):
    """What an object uses, apart from the feature it builds on. FreeCAD links that one again after a move."""
    chain = {"BaseFeature", "_Body"} | ({"Base"} if is_dress_up(obj) else set())
    linked = {p: {o for o, _ in links(obj, p)} for p in obj.PropertiesList}
    found = set().union(*(o for p, o in linked.items() if p not in chain))
    known = set().union(*linked.values())
    found |= {o for o in obj.OutList if o not in known}
    # a formula can use the feature below too
    text = " ".join(e[1] for e in obj.ExpressionEngine)
    for o in known - found:
        if f"<<{o.Label}>>" in text or re.search(rf"\b{re.escape(o.Name)}\b", text):
            found.add(o)
    return found


def needed_solids(obj, body):
    """{feature: what uses it} for the features of this body that obj needs, directly or through sketches and others."""
    steps, found, seen = set(solids(body)), {}, {obj, body}
    todo = [obj]
    while todo:
        user = todo.pop()
        for o in needs(user):
            if o in steps and o is not obj:
                found.setdefault(o, user)
            elif o is body and user is not obj:
                raise Refused(f"{user.Label} uses the whole body.")
            elif o not in seen:
                seen.add(o)
                todo.append(o)
    return found


def own_items(feature, body):
    """The sketches, planes and others that only this feature uses, in the body's order."""
    steps, group = set(solids(body)), set(body.Group)
    found, todo = set(), [feature]
    while todo:
        for o in todo.pop().OutList:
            if o in group and o not in steps and o not in found:
                found.add(o)
                todo.append(o)
    while True:                                # drop those that something else uses as well
        shared = {o for o in found if any(u not in found and u is not feature and u is not body for u in o.InList)}
        if not shared:
            return [o for o in body.Group if o in found]
        found -= shared


# the same geometry -------------------------------------------------------------
def points(edge):
    first, last = edge.ParameterRange
    return [edge.valueAt(first + (last - first) * (i + 0.5) / 7) for i in range(7)]


def on_edge(edge, other):
    """How many of seven points of one edge are on the other."""
    import Part
    return sum(other.distToShape(Part.Vertex(p))[0] < CLOSE for p in points(edge))


def same(a, b):
    """Whether two vertices, edges or faces are the same one, which may have been trimmed or extended."""
    if a.ShapeType != b.ShapeType:
        return False
    if a.ShapeType == "Vertex":
        return a.Point.distanceToPoint(b.Point) < CLOSE
    box = App.BoundBox(a.BoundBox)
    box.enlarge(CLOSE)
    if not box.intersect(b.BoundBox):
        return False
    if a.ShapeType == "Edge":
        if a.Degenerated or b.Degenerated or a.Curve.TypeId != b.Curve.TypeId:
            return False
        return max(on_edge(a, b), on_edge(b, a)) >= 3   # two edges that cross share a single point
    if a.ShapeType == "Face":
        return a.Surface.TypeId == b.Surface.TypeId and a.common(b).Area > CLOSE
    return False


def matching(shape, old):
    """The names of the parts of a shape that are the same as an old one."""
    parts = {"Vertex": shape.Vertexes, "Edge": shape.Edges, "Face": shape.Faces}[old.ShapeType]
    return [f"{old.ShapeType}{i}" for i, part in enumerate(parts, 1) if same(old, part)]


def element(obj, name):
    """A copy of the face, edge or point that a name stands for, or None."""
    try:
        shape = obj.getSubObject(name)
        return shape.copy() if shape and shape.ShapeType in ("Vertex", "Edge", "Face") else None
    except Exception:
        return None


# before the move -----------------------------------------------------------------
def new_order(body, feature, after):
    order = [o for o in solids(body) if o is not feature]
    order.insert(order.index(after) + 1 if after else 0, feature)
    return order


def maker(feature, old, order):
    """The first feature whose result has this edge or face."""
    for o in order[:order.index(feature)]:
        if matching(o.Shape, old):
            return o
    return None


def dress_up_names(feature):
    return [] if getattr(feature, "UseAllEdges", False) or not feature.Base else [n for n in feature.Base[1] if n]


def blocked():
    """Why nothing can be moved now, or None."""
    if Gui.Control.activeDialog() or Gui.ActiveDocument and Gui.ActiveDocument.getInEdit():
        return "Close the open tool or sketch first."
    return None


def refusal(feature, after):
    """Why a feature can't go behind another one (None is the start of the body), or None if it can."""
    try:
        check_order(feature, after)
    except Refused as e:
        return str(e)
    return blocked()


def check_order(feature, after):
    body = body_of(feature)
    doc = feature.Document
    if not body or feature not in solids(body):
        raise Refused("Only features of a body can be moved.")
    if feature not in active(body) or after and after not in active(body):
        raise Refused("Drag the rollback bar below the feature first.")
    if not doc.UndoMode or doc.RecomputesFrozen:
        raise Refused("This needs undo and recomputing to be on.")
    old, order = solids(body), new_order(body, feature, after)
    if old[0].isDerivedFrom("PartDesign::FeatureBase") and (feature is old[0] or not after):
        raise Refused(f"{old[0].Label} is what the body starts from, so it stays first.")
    broken = next((o for o in body.Group if not o.isValid()), None)
    if broken:
        raise Refused(f"{broken.Label} has an error. Repair it first.")
    first = order[0]
    if is_dress_up(first) or first.isDerivedFrom("PartDesign::Transformed") or first.TypeId in CUTS \
            or "Subtractive" in first.TypeId or first.isDerivedFrom("PartDesign::Boolean"):
        raise Refused(f"{first.Label} needs a solid to work on, so it can't be first.")
    for o in order:
        lost = set(old[:old.index(o)]) - set(order[:order.index(o)])
        if not lost:
            continue
        for need, user in needed_solids(o, body).items():
            if need in lost:
                through = "" if user is o else f" through {user.Label}"
                raise Refused(f"{o.Label} needs {need.Label}{through}, so it can't come before it.")
        for name in dress_up_names(o) if is_dress_up(o) else []:
            shape = element(o.Base[0], name)
            source = maker(o, shape, old) if shape else None
            if not source:
                raise Refused(f"It isn't clear where {o.Label} gets its {name} from.")
            if source in lost:
                kind = "a face" if name.startswith("Face") else "an edge"
                raise Refused(f"{o.Label} uses {kind} of {source.Label}, so it can't come before it.")


# the move --------------------------------------------------------------------------
def references(doc, body):
    """{(object, property, target, name): shape} for all that points into the body, but for the edges of dress-ups."""
    inside, found = set(solids(body)) | {body}, {}
    for o in doc.Objects:
        for prop in o.PropertiesList:
            if prop == "Base" and is_dress_up(o):
                continue
            for target, names in links(o, prop):
                for name in names:
                    if not name or target not in inside and not set(target.getSubObjectList(name)) & inside:
                        continue
                    shape = element(target, name)
                    if shape:
                        found[o, prop, target, name] = shape
    return found


def placements(doc):
    return {o: o.Placement.copy() for o in doc.Objects if hasattr(o, "AttachmentSupport") and o.AttachmentSupport}


def move(feature, after):
    """Do it, in one step for undo. Return why it wasn't possible, or None."""
    reason = refusal(feature, after)
    if reason:
        return reason
    body, doc = body_of(feature), feature.Document
    order = new_order(body, feature, after)
    if order == solids(body):
        return None
    doc.openTransaction(f"Move {feature.Label}")
    try:
        rearrange(doc, body, feature, after, order)
    except Refused as e:
        doc.abortTransaction()
        return str(e)
    except Exception as e:
        doc.abortTransaction()
        App.Console.PrintError(f"Blueslate: moving {feature.Label} failed: {e}\n")
        return f"FreeCAD could not move it: {e}"
    doc.commitTransaction()
    return None


def rearrange(doc, body, feature, after, order):
    count, tip = len(active(body)), body.Tip
    tip_shown = tip.Visibility
    worked = [o for o in doc.Objects if o.isValid()]
    old_references, old_places = references(doc, body), placements(doc)
    edges = {o: [element(o.Base[0], n) for n in dress_up_names(o)] for o in order if is_dress_up(o)}

    last = after
    for o in own_items(feature, body) + [feature]:   # as FreeCAD's own command does it
        body.removeObject(o)
        body.insertObject(o, last, True)
        last = o
    if solids(body) != order:
        raise Refused("FreeCAD put it in another place.")
    if body.Tip != order[count - 1]:
        body.Tip = order[count - 1]

    for before, o in zip([None] + order, order):
        if edges.get(o):
            doc.recompute([before])
            relink(o, before, edges[o])
        doc.recompute([o])
        if not o.isValid():
            raise Refused(f"{o.Label} would fail: {o.getStatusString()}")
    doc.recompute()
    if tip_shown and body.Tip != tip:
        tip.Visibility = False
        body.Tip.Visibility = True

    failed = next((o for o in worked if not o.isValid()), None)
    if failed:
        raise Refused(f"{failed.Label} would fail: {failed.getStatusString()}")
    for (o, prop, target, name), old in old_references.items():
        now = [n for t, names in links(o, prop) for n in names if t is target]
        shapes = [element(target, n) for n in now]
        if not any(s and same(old, s) for s in shapes):
            raise Refused(f"{o.Label} would lose {name} of {target.Label}, or use another one.")
    for o, olds in edges.items():              # the last recompute may have renamed something
        new = [element(o.Base[0], n) for n in dress_up_names(o)]
        if not all(any(n and same(old, n) for n in new) for old in olds) \
                or not all(n and any(same(old, n) for old in olds) for n in new):
            raise Refused(f"{o.Label} would use another edge or face.")
    for o, old in old_places.items():
        if not o.Placement.isSame(old, 1e-6):
            raise Refused(f"{o.Label} would move to another place.")


def relink(feature, base, edges):
    """Point a fillet or other dress-up to the same edges and faces, by where they are."""
    names = []
    for old in edges:
        found = matching(base.Shape, old)
        if not found:
            raise Refused(f"{feature.Label} would lose an edge or face that it uses.")
        names += [n for n in found if n not in names]
    if feature.Base[0] is not base or list(feature.Base[1]) != names:
        feature.Base = (base, names)


# the off switch -----------------------------------------------------------------------
class ToggleReorder:
    def GetResources(self):
        return {"MenuText": "Reorder by Dragging", "ToolTip": "Lets you drag features to another place in the feature "
                "tree", "Checkable": wanted()}

    def IsActive(self):
        return True

    def Activated(self, state=0):
        prefs.write("ReorderFeatures", bool(state))


def register():
    Gui.addCommand("Blueslate_ToggleReorder", ToggleReorder())
