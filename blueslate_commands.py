# SPDX-License-Identifier: LGPL-2.1-or-later
"""The commands that switch one setting on or off, for the View menu, the command search and the user's own keys."""
import FreeCADGui as Gui

import blueslate_prefs as prefs


class Toggle:
    def __init__(self, text, tip, key, effect=None):
        self.text, self.tip, self.key, self.effect = text, tip, key, effect

    def GetResources(self):
        return {"MenuText": self.text, "ToolTip": self.tip, "Checkable": prefs.read(self.key)}

    def IsActive(self):
        return prefs.themed()                  # under a stock theme the change would show only after the next theme

    def Activated(self, state=0):
        prefs.write(self.key, bool(state))
        if self.effect:
            self.effect()


def tick(command, on):
    """Set the tick of a switch after its setting was changed elsewhere."""
    for action in Gui.Command.get("Blueslate_" + command).getAction():
        action.blockSignals(True)              # or FreeCAD runs the command, which stores the value again
        action.setChecked(on)
        action.blockSignals(False)
