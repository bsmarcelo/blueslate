# SPDX-License-Identifier: LGPL-2.1-or-later
"""The new order is still there after saving, closing FreeCAD and opening the file."""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import block, differences, order, snapshot  # noqa: E402

from freecad.Blueslate import blueslate_reorder as reorder  # noqa: E402

FILE = os.path.join(os.environ["FREECAD_USER_HOME"], "moved")


def plain(found):
    return json.loads(json.dumps(found))


def main():
    if PHASE == 1:
        doc = block()
        for name, after in (("Corner", "Pad"), ("PocketB", "Rim")):
            reason = reorder.move(doc.getObject(name), doc.getObject(after))
            check(reason is None, f"{name}: {reason}")
        doc.saveAs(FILE + ".FCStd")
        with open(FILE + ".json", "w") as f:
            json.dump(snapshot(doc), f)
        return
    doc = App.openDocument(FILE + ".FCStd")
    wait(1000)
    with open(FILE + ".json") as f:
        saved = json.load(f)
    for again in (False, True):
        if again:
            for o in doc.Objects:
                o.touch()
            doc.recompute()
        check(order(doc.Body) == ["Pad", "Corner", "PocketA", "Rim", "PocketB"], f"The order is {order(doc.Body)}")
        found = differences(saved, plain(snapshot(doc)))
        check(not found, f"After opening{' and recomputing' if again else ''}: {found}")


run(main)
