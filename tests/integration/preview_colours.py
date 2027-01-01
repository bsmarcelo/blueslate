# SPDX-License-Identifier: LGPL-2.1-or-later
"""Previews of open tools use the theme's colours, errors stand out, and a stock theme gives FreeCAD's back."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403

STOCK = "FreeCAD Light"
FEATURES = {"Pad": "PreviewAdditiveColor", "Pocket": "PreviewSubtractiveColor", "Boolean": "PreviewCommonColor",
            "Fillet": "PreviewDressUpColor"}
FREECAD = {"PreviewAdditiveColor": "#00ff99", "PreviewSubtractiveColor": "#ff0000", "PreviewCommonColor": "#ffff00",
           "PreviewDressUpColor": "#ff00ff"}   # the defaults in PartDesign's StyleParameters.h
ERROR = "#ff0000"


def colours(name):
    """The preview colours a theme should give, by parameter."""
    if name == STOCK:
        return FREECAD
    with open(os.path.join(ADDON, name, "parameters", f"{name}.yaml"), encoding="utf-8") as f:
        found = dict(re.findall(r'^(Preview\w+Color): "(#[0-9a-f]{6})"$', f.read(), re.M))
    check(set(found) == set(FREECAD), f"{name} sets {sorted(found)}")
    check(len(set(found.values())) == len(found), f"{name} uses one colour twice: {found}")
    return found


def add_common(doc):
    """A second body, beside the first, that keeps what it has in common with a third one."""
    bodies = []
    for name, x in (("Plate", 0), ("Tool", 15)):
        body = doc.addObject("PartDesign::Body", name)
        box = body.newObject("PartDesign::AdditiveBox", name + "Box")
        box.Length, box.Width, box.Height = 30, 30, 10
        body.Placement.Base = App.Vector(x, 30, 0)
        bodies.append(body)
    doc.recompute()
    boolean = bodies[0].newObject("PartDesign::Boolean", "Boolean")
    boolean.setObjects([bodies[1]])
    boolean.Type = "Common"
    doc.recompute()
    check(boolean.isValid(), "The boolean did not build")


def drawn(colour):
    """How many pixels of the 3D view have this colour. Preview lines are drawn without shading."""
    screen = QtGui.QGuiApplication.primaryScreen()
    corner = port().mapToGlobal(QtCore.QPoint(0, 0))
    image = screen.grabWindow(0, corner.x(), corner.y(), port().width(), port().height()).toImage()
    data = bytes(image.convertToFormat(QtGui.QImage.Format_RGBA8888).constBits())
    wanted = QtGui.QColor(colour).getRgb()[:3]
    return sum(all(abs(a - b) <= 3 for a, b in zip(data[i:i + 3], wanted, strict=True)) for i in range(0, len(data), 4))


def open_tool(doc, name):
    Gui.ActiveDocument.setEdit(doc.getObject(name))
    wait_until(lambda: Gui.Control.activeDialog(), f"the Tasks panel of {name}")
    wait(1000)


def close_tool():
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()
    wait(500)


def check_previews(doc, name):
    """Each tool draws its preview in the colour of this theme."""
    trigger("Std_ViewFitAll")
    for feature, parameter in FEATURES.items():
        colour = colours(name)[parameter]
        open_tool(doc, feature)
        shot(f"{name}-{feature}".replace(" ", "-"))
        value = QtGui.QColor.fromRgbF(*doc.getObject(feature).ViewObject.PreviewColor[:3]).name()
        check(value == colour, f"{name}: the preview of {feature} is {value}, not {colour}")
        check(drawn(colour) > 50, f"{name}: the preview of {feature} is not drawn in {colour}")
        close_tool()


def check_error(doc, name):
    """A fillet that is too large turns from its own colour to FreeCAD's error colour, and back."""
    dress_up = colours(name)["PreviewDressUpColor"]
    open_tool(doc, "Fillet")
    field = mw().findChild(QtWidgets.QAbstractSpinBox, "filletRadius")

    def radius(value):
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, value)
        QTest.keyClick(field, Qt.Key_Tab)
        wait(1500)
    radius("200 mm")                           # so far that the red arrows for dragging it are out of view
    shot(f"{name}-error".replace(" ", "-"))
    red, own = drawn(ERROR), drawn(dress_up)
    check(red > 50, f"{name}: the error is not drawn in red ({red} pixels)")
    check(own == 0, f"{name}: a fillet with an error still has {own} pixels of its own colour")
    radius("2 mm")
    check(drawn(dress_up) > 50, f"{name}: the preview does not come back after an error")
    close_tool()


def part():
    doc = new_part()
    add_common(doc)
    return doc


def main():
    first = theme()
    doc = part()
    check_previews(doc, first)
    check_error(doc, first)
    Gui.Selection.addSelection(doc.getObject("Body"))
    wait(500)
    shot(f"{first}-selected".replace(" ", "-"))
    Gui.Selection.clearSelection()

    # FreeCAD gives a feature its colour when it is made or loaded, not when the theme changes
    other = next(t for t in ("Blueslate Dark", "Blueslate Light") if t != first)
    path = os.path.join(App.getUserAppDataDir(), "part.FCStd")
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    apply_theme(other)
    doc = App.openDocument(path)
    wait(1000)
    check_previews(doc, other)
    App.closeDocument(doc.Name)

    apply_theme(STOCK)
    check_previews(part(), STOCK)


run(main)
