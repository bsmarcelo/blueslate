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

from . import blueslate_prefs as prefs

translate = App.Qt.translate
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
    value = getattr(obj, prop)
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
                raise Refused(translate("Blueslate", "{feature} uses the whole body.").format(feature=user.Label))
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


def surroundings(part):
    """The box that a part must touch to be the same as this one."""
    box = App.BoundBox(part.BoundBox)
    box.enlarge(CLOSE)
    return box


def same(a, b, box=None):
    """Whether two vertices, edges or faces are the same one, which may have been trimmed or extended. `box` is the
    surroundings of `a`, for comparing it with many others."""
    if a.ShapeType != b.ShapeType:
        return False
    if a.ShapeType == "Vertex":
        return a.Point.distanceToPoint(b.Point) < CLOSE
    if not (box or surroundings(a)).intersect(b.BoundBox):
        return False
    if a.ShapeType == "Edge":
        if a.Degenerated or b.Degenerated or a.Curve.TypeId != b.Curve.TypeId:
            return False
        return max(on_edge(a, b), on_edge(b, a)) >= 3   # two edges that cross share a single point
    if a.ShapeType == "Face":
        return a.Surface.TypeId == b.Surface.TypeId and a.common(b).Area > CLOSE
    return False


def compare(shape, old):
    """Go through the parts of a shape, and give the name of each that is the same as an old one, or None."""
    parts = {"Vertex": shape.Vertexes, "Edge": shape.Edges, "Face": shape.Faces}[old.ShapeType]
    box = surroundings(old)
    for i, part in enumerate(parts, 1):
        yield f"{old.ShapeType}{i}" if same(old, part, box) else None


def matching(shape, old):
    """The names of the parts of a shape that are the same as an old one."""
    return [name for name in compare(shape, old) if name]


def element(obj, name):
    """A copy of the face, edge or point that a name stands for, or None."""
    try:
        shape = obj.getSubObject(name)         # a name that it doesn't have gives an empty shape
        found = shape and not shape.isNull() and shape.ShapeType in ("Vertex", "Edge", "Face")
        return shape.copy() if found else None
    except App.Base.FreeCADError:              # OpenCASCADE can't make it
        return None


# before the move -----------------------------------------------------------------
def new_order(body, feature, after):
    order = [o for o in solids(body) if o is not feature]
    order.insert(order.index(after) + 1 if after else 0, feature)
    return order


def find_maker(feature, old, order):
    """Look for the first feature whose result has this edge or face. Gives None after each part that isn't it."""
    for o in order[:order.index(feature)]:
        for name in compare(o.Shape, old):
            yield o if name else None


def dress_up_names(feature):
    return [] if getattr(feature, "UseAllEdges", False) or not feature.Base else [n for n in feature.Base[1] if n]


def blocked():
    """Why nothing can be moved now, or None."""
    if Gui.Control.activeDialog() or Gui.ActiveDocument and Gui.ActiveDocument.getInEdit():
        return translate("Blueslate", "Close the open tool or sketch first.")
    return None


def refusal(feature, after):
    """Why a feature can't go behind another one (None is the start of the body), or None if it can."""
    try:
        for _ in Check(feature).steps(after):
            pass
    except Refused as e:
        return str(e)
    return blocked()


class Check:
    """Finds out whether a feature can go to different places while nothing else changes, as during a drag.

    Comparing shapes can take seconds in a body with many features. So it is done in small steps, and what was found for
    one place counts for the others.
    """

    def __init__(self, feature):
        self.feature, self.body = feature, body_of(feature)
        self.needed = {}                       # feature -> needed_solids of it, or why it can't be told
        self.sources = {}                      # (feature, name of an edge or face) -> where that comes from
        self.searches = {}                     # the same for those still being looked for

    def steps(self, after):
        """Raise Refused if the feature can't go there. The caller can pause after each step, or leave it at that.

        What the features use takes little time and comes first. Then come the edges and faces."""
        old, order = self.orders(after)
        behind = []                            # (a feature, what would no longer be before it)
        for o in order:
            lost = set(old[:old.index(o)]) - set(order[:order.index(o)])
            if not lost:
                continue
            behind.append((o, lost))
            for need, user in self.needs(o).items():
                if need in lost:
                    if user is o:
                        text = translate("Blueslate", "{feature} needs {other}, so it can't come before it.")
                    else:
                        text = translate("Blueslate", "{feature} needs {other} through {user}, so it can't come before "
                                                      "it.")
                    raise Refused(text.format(feature=o.Label, other=need.Label, user=user.Label))
            yield
        for o, lost in behind:
            for name in dress_up_names(o) if is_dress_up(o) else []:
                yield from self.look_for(o, name, old)
                source = self.sources[o, name]
                if not source:
                    text = translate("Blueslate", "It isn't clear where {feature} gets its {name} from.")
                    raise Refused(text.format(feature=o.Label, name=name))
                if source in lost:
                    if name.startswith("Face"):
                        text = translate("Blueslate", "{feature} uses a face of {other}, so it can't come before it.")
                    else:
                        text = translate("Blueslate", "{feature} uses an edge of {other}, so it can't come before it.")
                    raise Refused(text.format(feature=o.Label, other=source.Label))

    def orders(self, after):
        """The features as they are, and as they would be. Refuses what no order can change."""
        feature, body, doc = self.feature, self.body, self.feature.Document
        if not body or feature not in solids(body):
            raise Refused(translate("Blueslate", "Only features of a body can be moved."))
        if feature not in active(body) or after and after not in active(body):
            raise Refused(translate("Blueslate", "Drag the rollback bar below the feature first."))
        if not doc.UndoMode or doc.RecomputesFrozen:
            raise Refused(translate("Blueslate", "This needs undo and recomputing to be on."))
        old, order = solids(body), new_order(body, feature, after)
        if old[0].isDerivedFrom("PartDesign::FeatureBase") and (feature is old[0] or not after):
            text = translate("Blueslate", "{feature} is what the body starts from, so it stays first.")
            raise Refused(text.format(feature=old[0].Label))
        broken = next((o for o in body.Group if not o.isValid()), None)
        if broken:
            text = translate("Blueslate", "{feature} has an error. Repair it first.")
            raise Refused(text.format(feature=broken.Label))
        first = order[0]
        if is_dress_up(first) or first.isDerivedFrom("PartDesign::Transformed") or first.TypeId in CUTS \
                or "Subtractive" in first.TypeId or first.isDerivedFrom("PartDesign::Boolean"):
            text = translate("Blueslate", "{feature} needs a solid to work on, so it can't be first.")
            raise Refused(text.format(feature=first.Label))
        return old, order

    def needs(self, o):
        if o not in self.needed:
            try:
                self.needed[o] = needed_solids(o, self.body)
            except Refused as e:
                self.needed[o] = e
        if isinstance(self.needed[o], Refused):
            raise self.needed[o]
        return self.needed[o]

    def look_for(self, o, name, order):
        """Find the source of an edge or face, and go on where an earlier search was left."""
        if (o, name) in self.sources:
            return
        if (o, name) not in self.searches:
            shape = element(o.Base[0], name)
            self.searches[o, name] = find_maker(o, shape, order) if shape else iter(())
        for source in self.searches[o, name]:
            if source:
                break
            yield
        else:
            source = None
        self.sources[o, name] = source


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
    doc.openTransaction(translate("Blueslate", "Move {feature}").format(feature=feature.Label))
    try:
        rearrange(doc, body, feature, after, order)
    except Refused as e:
        doc.abortTransaction()
        return str(e)
    except Exception as e:
        doc.abortTransaction()
        App.Console.PrintError(f"Blueslate: moving {feature.Label} failed: {e}\n")
        return translate("Blueslate", "FreeCAD could not move it: {error}").format(error=e)
    doc.commitTransaction()
    return None


def rearrange(doc, body, feature, after, order):
    """Move it, and raise Refused if anything else is then not as it was."""
    count, tip = len(active(body)), body.Tip
    tip_shown = tip.Visibility
    worked = [o for o in doc.Objects if o.isValid()]
    old_references, old_places = references(doc, body), placements(doc)
    edges = {o: [element(o.Base[0], n) for n in dress_up_names(o)] for o in order if is_dress_up(o)}

    insert_behind(body, feature, after)
    if solids(body) != order:
        raise Refused(translate("Blueslate", "FreeCAD put it in another place."))
    if body.Tip != order[count - 1]:
        body.Tip = order[count - 1]
    build(doc, order, edges)
    if tip_shown and body.Tip != tip:
        tip.Visibility = False
        body.Tip.Visibility = True

    check_valid(worked)
    check_references(old_references)
    check_edges(edges)
    check_places(old_places)


def insert_behind(body, feature, after):
    """Give the feature and what belongs to it another place in the body."""
    last = after
    for o in own_items(feature, body) + [feature]:   # as FreeCAD's own command does it
        body.removeObject(o)
        body.insertObject(o, last, True)
        last = o


def build(doc, order, edges):
    """Recompute one feature after the other, and find the edges of each dress-up again on the one before it."""
    for before, o in zip([None] + order, order, strict=False):
        if edges.get(o):
            doc.recompute([before])
            relink(o, before, edges[o])
        doc.recompute([o])
        if not o.isValid():
            raise Refused(would_fail(o))
    doc.recompute()


def would_fail(feature):
    text = translate("Blueslate", "{feature} would fail: {error}")
    return text.format(feature=feature.Label, error=feature.getStatusString())


def check_valid(worked):
    failed = next((o for o in worked if not o.isValid()), None)
    if failed:
        raise Refused(would_fail(failed))


def check_references(old_references):
    for (o, prop, target, name), old in old_references.items():
        now = [n for t, names in links(o, prop) for n in names if t is target]
        shapes = [element(target, n) for n in now]
        if not any(s and same(old, s) for s in shapes):
            text = translate("Blueslate", "{feature} would lose {name} of {other}, or use another one.")
            raise Refused(text.format(feature=o.Label, name=name, other=target.Label))


def check_edges(edges):
    for o, olds in edges.items():              # the last recompute may have renamed something
        new = [element(o.Base[0], n) for n in dress_up_names(o)]
        if not all(any(n and same(old, n) for n in new) for old in olds) \
                or not all(n and any(same(old, n) for old in olds) for n in new):
            text = translate("Blueslate", "{feature} would use another edge or face.")
            raise Refused(text.format(feature=o.Label))


def check_places(old_places):
    for o, old in old_places.items():
        if not o.Placement.isSame(old, 1e-6):
            text = translate("Blueslate", "{feature} would move to another place.")
            raise Refused(text.format(feature=o.Label))


def relink(feature, base, edges):
    """Point a fillet or other dress-up to the same edges and faces, by where they are."""
    names = []
    for old in edges:
        found = matching(base.Shape, old)
        if not found:
            text = translate("Blueslate", "{feature} would lose an edge or face that it uses.")
            raise Refused(text.format(feature=feature.Label))
        names += [n for n in found if n not in names]
    if feature.Base[0] is not base or list(feature.Base[1]) != names:
        feature.Base = (base, names)
