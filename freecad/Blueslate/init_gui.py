# SPDX-License-Identifier: LGPL-2.1-or-later
"""Start Blueslate. FreeCAD imports this once the interface is there, after running the InitGui.py of every add-on."""
import os
import sys
import traceback

import FreeCAD as App


def older():
    """The folder of a version up to 0.0.19 that has started already, or None. Its modules had no package. It can be in
    this folder, if an old version was unzipped over this one, or in another one."""
    return next((os.path.dirname(getattr(module, "__file__", None) or "") for name, module in list(sys.modules.items())
                 if name.startswith("blueslate_")), None)


def run():
    folder = older()
    if folder is not None:                     # two would fight over the toolbars, the panels and the settings
        here = os.path.dirname(os.path.abspath(__file__))
        App.Console.PrintWarning(f"Blueslate: an older version in {folder} has started, so the newer one in {here} "
                                 f"stays off. To use the newer one, delete {folder} and install it again.\n")
        return
    try:
        from . import start
        start.run()
    except Exception:                          # FreeCAD says nothing at all if a module is missing
        App.Console.PrintError(f"Blueslate could not start.\n{traceback.format_exc()}")


run()
