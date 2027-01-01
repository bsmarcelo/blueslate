# SPDX-License-Identifier: LGPL-2.1-or-later
"""Blueslate's settings: where they are stored, their defaults and limits, and whether a Blueslate theme is active.

A default is stored as no value. This module imports no other module of Blueslate, so each of them can use it.
"""
import FreeCAD as App

ROOT = "User parameter:BaseApp/Preferences/"
PARAM = App.ParamGet(ROOT + "Mod/Blueslate")   # also holds what the modules note for themselves
WINDOW = App.ParamGet(ROOT + "MainWindow")
DEFAULTS = {
    "Ribbon": True,
    "Tabs": "PartDesignWorkbench,SketcherWorkbench,PartWorkbench,AssemblyWorkbench,DraftWorkbench,"
            "TechDrawWorkbench,BIMWorkbench,CAMWorkbench",
    "FeatureTree": True,
    "ReorderFeatures": True,
    "OnePanel": True,
    "FitFree": True,
    "CompactMode": "Automatic",
    "CollapsePanels": True,
    "ZoomSmooth": True,
    "ZoomDuration": 130,                       # ms
    "ZoomDrift": 30,                           # %
    "SelectionToolbar": True,
    "ShortcutBox": True,
    "ShortcutKey": "Shift+S",
    "ShortcutsPart": "PartDesign_NewSketch,PartDesign_Pad,PartDesign_Pocket,PartDesign_Hole,PartDesign_Fillet,"
                     "PartDesign_Chamfer,PartDesign_LinearPattern,PartDesign_Mirrored,Std_Measure,Std_AlignToSelection",
    "ShortcutsSketch": "Sketcher_CreatePolyline,Sketcher_CreateCircle,Sketcher_CreateRectangle,Sketcher_CreateArc,"
                       "Sketcher_Dimension,Sketcher_Trimming,Sketcher_Projection,Sketcher_ToggleConstruction,"
                       "Sketcher_ConstrainTangent,Sketcher_LeaveSketch",
    "ShortcutsAssembly": "Assembly_Insert,Assembly_CreateJointFixed,Assembly_CreateJointRevolute,"
                         "Assembly_CreateJointSlider,Assembly_CreateJointDistance,Assembly_ToggleGrounded,"
                         "Assembly_SolveAssembly,Std_Measure",
}
RANGES = {"ZoomDuration": (40, 400), "ZoomDrift": (0, 100)}
CHOICES = {"CompactMode": ("Automatic", "Always", "Never")}


def group(path):
    """A group of FreeCAD's own preferences."""
    return App.ParamGet(ROOT + path)


def read(key):
    """What is stored, if it is a possible value, or else the default."""
    default = DEFAULTS[key]
    if isinstance(default, bool):
        return PARAM.GetBool(key, default)
    if isinstance(default, int):
        low, high = RANGES[key]
        return min(max(PARAM.GetInt(key, default), low), high)
    text = PARAM.GetString(key, default)
    return default if key in CHOICES and text not in CHOICES[key] else text


def names(key):
    """The names in a list with commas."""
    return split(read(key))


def split(text):
    return [n.strip() for n in text.split(",") if n.strip()]


def write(key, value):
    default = DEFAULTS[key]
    kind = {bool: "Bool", int: "Int", str: "String"}[type(default)]
    if value == default:
        getattr(PARAM, "Rem" + kind)(key)
    else:
        getattr(PARAM, "Set" + kind)(key, value)


def theme():
    return WINDOW.GetString("Theme", "")


def themed():
    """Whether a Blueslate theme is active. Blueslate does nothing under any other."""
    return theme().startswith("Blueslate ")
