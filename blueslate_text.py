# SPDX-License-Identifier: LGPL-2.1-or-later
"""Translations: where Blueslate's own are, short names for the ribbon's groups, and FreeCAD's names of commands.

Every other text is next to the code that shows it, as translate("Blueslate", "..."). tools/translations.py collects
them. A command's texts have the command's name as context, because FreeCAD looks them up there.
"""
import os

import FreeCAD as App
import FreeCADGui as Gui

translate = App.Qt.translate
QT_TRANSLATE_NOOP = App.Qt.QT_TRANSLATE_NOOP

# FreeCAD's translated names of toolbars often repeat the workbench, or are missing. These are the names without it, as
# `short_name` gives them, of groups that this happens to. A language without a translation here keeps FreeCAD's name.
GROUPS = (
    QT_TRANSLATE_NOOP("BlueslateGroups", "Analyze"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Annotation"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Attributes"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Boolean"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Centerlines"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Creation"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Cutting"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Decoration"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Dimensions"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Dress-Up"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Extend Dimensions"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "File Access"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Geometrical Analysis"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Helper"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Inspection"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Joints"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Modeling"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Modification"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Modify"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Pages"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Segmentation"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Snap"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Stacking"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Tools"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Transformation"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Utility"),
    QT_TRANSLATE_NOOP("BlueslateGroups", "Views"),
)


def start():
    """Let FreeCAD find Blueslate's translations. It loads the one for its language, now and after each change."""
    Gui.addLanguagePath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "translations"))
    Gui.updateLocale()


def group_name(short):
    return translate("BlueslateGroups", short)


def of_command(name, key="menuText"):
    """A command's menu text or tooltip in the user's language. Command.getInfo() gives FreeCAD's English one.

    FreeCAD looks up those of a command written in C++ by its class, which Python can't see. These are the usual names
    of the class. Any other one stays English until a workbench has shown the command, which gives it an action.
    """
    text = Gui.Command.get(name).getInfo()[key]
    short = name.replace("_", "")
    for context in (name, "Cmd" + short, "StdCmd" + name.partition("_")[2], "Std" + short):
        found = translate(context, text)
        if found != text:
            return found
    return text
