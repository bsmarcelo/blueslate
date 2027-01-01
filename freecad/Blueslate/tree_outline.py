# SPDX-License-Identifier: LGPL-2.1-or-later
"""What the feature tree shows of a document, read without making any row."""
import collections

import FreeCAD as App

translate = App.Qt.translate
QT_TRANSLATE_NOOP = App.Qt.QT_TRANSLATE_NOOP
PLANES = (("XZ_Plane", QT_TRANSLATE_NOOP("Blueslate", "Front Plane")),
          ("XY_Plane", QT_TRANSLATE_NOOP("Blueslate", "Top Plane")),
          ("YZ_Plane", QT_TRANSLATE_NOOP("Blueslate", "Right Plane")),
          ("Origin", QT_TRANSLATE_NOOP("Blueslate", "Origin")))
BRANCHES = "step", "object", "body"            # the kinds of rows that can have rows below them


def origin_of(obj):
    return next((p for p in obj.InList if is_a(p, "App::Origin")), None)


def is_shown(obj):
    """Planes only show when the origin that holds them does."""
    origin = origin_of(obj) if is_a(obj, "App::DatumElement") else None
    return obj.Visibility and (origin is None or origin.Visibility)


def is_a(obj, kind):
    try:
        return obj.isDerivedFrom(kind)
    except ReferenceError:                     # the object was deleted
        return False


def is_solid_step(obj):
    """A feature that can be a body's tip."""
    return is_a(obj, "PartDesign::Feature") and not is_a(obj, "PartDesign::SubShapeBinder")


def is_loose(obj):
    return bool(is_a(obj, "Sketcher::SketchObject") and obj.GeometryCount and not obj.FullyConstrained)


def split_at_tip(body):
    """The body's rows in order, and how many of them come before the rollback bar."""
    items = [o for o in body.Group if o]
    solids = [i for i, o in enumerate(items) if is_solid_step(o)]
    if not solids:
        return items, len(items)
    tip = items.index(body.Tip) if body.Tip in items else -1
    later = [i for i in solids if i > tip]
    return items, (later[0] if later else len(items))


def claimed(obj):
    try:
        view = obj.ViewObject                  # some kinds of objects have none
        return [o for o in view.claimChildren() if o] if view else []
    except ReferenceError:                     # the object was deleted
        return []


Line = collections.namedtuple("Line", "obj kind text dim failed")
Line.__doc__ = """What a row says, before there is a row. `dim` is for what the rollback bar leaves out."""


class Outline:
    """What the tree shows of a document, read once for each rebuild and without making any row.

    An object can be inside several others, and each of those rows has rows of its own. Their number can double with
    every level, so what is asked about all of them is answered here, where each object counts once.
    """

    def __init__(self, doc):
        self.children = {o: claimed(o) for o in doc.Objects}
        # What no other object holds as a child, as in FreeCAD's tree. `RootObjects` also leaves out what is only used.
        held = {c.Name for o, inside in self.children.items() for c in inside if c.Document is doc and c is not o}
        self.tops = [o for o in doc.Objects if o.Name not in held]
        self.lines = {}                        # object -> the lines below it
        self.holder = dict.fromkeys(self.tops)     # object -> the first one that it is inside
        self.failed = {}                       # object -> the labels of what failed below it
        self.order = []                        # the objects, each one after those below it
        self.read()
        self.names = {o.Name: o for o in self.holder if o.Document is doc}
        self.foreign = {o.Name for o in self.holder if o.Document is not doc}    # a row has only the name

    def claimed(self, obj):
        if obj not in self.children:           # in another document
            self.children[obj] = claimed(obj)
        return self.children[obj]

    def read(self):
        """Visit every object once. This is no recursion, because objects can be nested deeper than Python allows."""
        todo = [(o, False) for o in reversed(self.tops)]
        while todo:
            obj, leaving = todo.pop()
            if leaving:
                labels = {}                    # as a set that keeps the order
                for line in self.lines[obj]:
                    if line.failed:
                        labels[line.obj.Label] = None
                    if line.kind in BRANCHES:  # one that is still being read holds itself, and has no row in there
                        labels.update(dict.fromkeys(self.failed.get(line.obj, ())))
                self.failed[obj] = list(labels)
                self.order.append(obj)
            elif obj not in self.lines:
                self.lines[obj] = self.body_lines(obj) if is_a(obj, "PartDesign::Body") else self.object_lines(obj)
                todo.append((obj, True))
                for line in reversed(self.lines[obj]):
                    self.holder.setdefault(line.obj, obj)
                    if line.kind in BRANCHES:
                        todo.append((line.obj, False))

    def line(self, obj, kind="object", dim=False, text=None):
        """`text` replaces the label, and such a row can't be renamed."""
        failed = "Invalid" in obj.State or "Error" in obj.State
        text = text or (translate("Blueslate", "Mates") if is_a(obj, "Assembly::JointGroup") else None)
        text = text or ("(-) " if is_loose(obj) else "") + obj.Label   # as SolidWorks marks it
        return Line(obj, kind, "⚠ " + text if failed else text, dim, failed)

    def object_lines(self, obj):
        children = [c for c in self.claimed(obj) if c is not obj and not is_a(c, "App::Origin")]
        if is_a(obj, "Assembly::AssemblyObject"):    # components first, mates last
            children.sort(key=lambda c: is_a(c, "Assembly::JointGroup"))
        return [self.line(c, "body" if is_a(c, "PartDesign::Body") else "object") for c in children]

    def body_lines(self, body):
        material = getattr(getattr(body, "ShapeMaterial", None), "Name", "")
        if material and material != "Default":
            text = translate("Blueslate", "Material: {name}").format(name=material)
        else:
            text = translate("Blueslate", "Material: not specified")
        lines = [Line(body, "material", text, False, False)]
        if getattr(body, "Origin", None):
            parts = {getattr(o, "Role", ""): o for o in body.Origin.OriginFeatures}
            lines += [self.line(parts[role], "plane", text=translate("Blueslate", name))
                      for role, name in PLANES if role in parts]
        items, active = split_at_tip(body)
        nested = {c.Name for o in items for c in self.claimed(o)}
        bar = Line(body, "bar", "", False, False)
        for i, o in enumerate(items):
            if i == active:
                lines.append(bar)
            if o.Name not in nested:
                lines.append(self.line(o, "step" if is_solid_step(o) else "object", i >= active))
        return lines if bar in lines else [*lines, bar]

    def rename(self, obj):
        """An object has another label, and nothing else has changed."""
        for lines in self.lines.values():
            for i, line in enumerate(lines):
                if line.obj is obj and line.kind in BRANCHES:
                    lines[i] = self.line(obj, line.kind, line.dim)

    def search(self, text):
        """The objects with a match somewhere below them, and how many things match."""
        inside, found = set(), set()           # a body has two rows, and its material is something else
        for obj in self.order:
            for line in self.lines[obj]:
                if line.kind != "bar" and text in line.text.lower():
                    found.add((line.obj, line.kind == "material"))
                    inside.add(obj)
                elif line.kind in BRANCHES and line.obj in inside:
                    inside.add(obj)
        found.update((o, False) for o in self.tops if text in self.line(o).text.lower())
        return inside, len(found)

    def way_to(self, name):
        """The objects from the top down to the one with this name, or nothing if the tree doesn't show it."""
        obj, way = self.names.get(name), []
        while obj:
            way.append(obj)
            obj = self.holder[obj]
        return way[::-1]
