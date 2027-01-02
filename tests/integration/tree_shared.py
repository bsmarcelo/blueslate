# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objects that are inside several others don't multiply the rows, and what has no row yet is still found."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import tree as blueslate_tree  # noqa: E402
from freecad.Blueslate import tree_panel as blueslate_tree_panel  # noqa: E402
from freecad.Blueslate import tree_rows as blueslate_tree_rows  # noqa: E402

LEVELS = 12


def made():
    """The rows that exist. `rows` of the harness would make all of them."""
    return list(blueslate_tree_rows.below(feature_tree().invisibleRootItem()))


def made_for(name):
    return [r for r in made() if r.data(0, NAME) == name]


def rebuilt():
    wait(600)
    return len(made())


def unfold(name, on=True):
    made_for(name)[0].setExpanded(on)
    wait(100)


def more(entry):
    panel = blueslate_tree._panel
    click(panel.header.more)
    menu = wait_until(lambda: next((m for m in panel.findChildren(QtWidgets.QMenu) if m.isVisible()), None), "the menu")
    next(a for a in menu.actions() if a.text() == entry).trigger()
    menu.close()
    wait(300)


def drawn(row):
    tree, option = feature_tree(), QtWidgets.QStyleOptionViewItem()
    tree.itemDelegate().initStyleOption(option, tree.indexFromItem(row))
    return option.text


def main():
    arrange_docked()
    doc = new_document("Shared")
    last = [doc.addObject("Part::Box", f"Leaf{i}") for i in (0, 1)]
    for level in range(1, LEVELS + 1):         # both of a level use both of the level below
        last = [doc.addObject("Part::Fuse", f"Level{level}Number{i}") for i in (0, 1)]
        for one in last:
            one.Base, one.Tool = (doc.getObject(f"Level{level - 1}Number{i}" if level > 1 else f"Leaf{i}")
                                  for i in (0, 1))
    alone = doc.addObject("App::DocumentObjectGroup", "Alone")
    alone.addObject(doc.addObject("Part::Box", "Inside"))

    # folded: a document, two fuses and a group, whatever is inside them
    check(rebuilt() == 4, f"{len(made())} rows for a folded tree of {len(doc.Objects)} objects")
    top = f"Level{LEVELS}Number0"
    arrow = QtWidgets.QTreeWidgetItem.ShowIndicator
    check(made_for(top)[0].childIndicatorPolicy() == arrow, "No arrow on a row with rows inside")

    # one arrow makes one level, and is remembered
    unfold(top)
    check(len(made()) == 6, f"{len(made())} rows after one arrow")
    unfold(f"Level{LEVELS - 1}Number1")
    check(rebuilt() == 8, f"{len(made())} rows after two arrows")
    blueslate_tree._panel.schedule()
    check(rebuilt() == 8 and made_for(top)[0].isExpanded() and made_for(f"Level{LEVELS - 1}Number1")[0].isExpanded(),
          "A rebuild forgot what was unfolded")
    unfold(top, False)
    blueslate_tree._panel.schedule()
    check(rebuilt() == 4, f"{len(made())} rows after folding the first one")

    # a failure deep inside
    doc.getObject("Leaf0").Length = 0
    doc.recompute()
    wait(600)
    check(len(made()) <= 4, f"{len(made())} rows to look for a failure")
    check(drawn(made_for(top)[0]).startswith("⚠ "), "A failure without a row isn't marked")
    check("Leaf0" in made_for(top)[0].toolTip(0), f"The tooltip is {made_for(top)[0].toolTip(0)}")
    check(not drawn(made_for("Alone")[0]).startswith("⚠ "), "A group without a failure is marked")
    doc.getObject("Leaf0").Length = 10
    doc.recompute()
    check(rebuilt() == 4, f"{len(made())} rows after the repair")

    # a selection in the 3D view
    Gui.Selection.addSelection(doc.Name, "Leaf1")
    wait(400)
    row = made_for("Leaf1")
    check(len(row) == 1 and row[0].isSelected(), "The selected object has no selected row")
    above = row[0].parent()
    while above:
        check(above.isExpanded(), f"{above.text(0)} is folded above the selected row")
        above = above.parent()
    # two for each level, and two more for the row unfolded by hand above
    check(len(made()) == 4 + 2 * LEVELS + 2, f"{len(made())} rows to show one object")
    shot("selected")
    Gui.Selection.clearSelection()
    more("Collapse All")
    blueslate_tree._panel.schedule()
    rebuilt()

    # the filter
    panel = blueslate_tree._panel
    panel.header.search.setChecked(True)
    panel.header.filter.setText("inside")
    wait(300)
    row = made_for("Inside")
    check(row and not row[0].isHidden() and row[0].parent().isExpanded(), "The filter doesn't show what it finds")
    check(panel.header.count.toolTip() == "1 found", panel.header.count.toolTip())
    check(made_for(top)[0].isHidden() and len(made()) < 8, f"{len(made())} rows to find one object")
    panel.header.filter.setText("leaf1")
    wait(300)
    check(panel.header.count.toolTip() == "1 found", panel.header.count.toolTip())
    check(made_for("Leaf1") or not made_for(top)[0].isHidden(), "The way to a match is hidden")
    check(len(made()) < 1.1 * blueslate_tree_panel.LIMIT, f"The filter made {len(made())} rows")
    check(not any(r.isHidden() for r in made_for(top)), "A branch with a match is hidden")
    panel.header.filter.setText("alone")              # what is inside a match is shown too, when it is unfolded
    wait(300)
    unfold("Alone")
    check(not made_for("Inside")[0].isHidden(), "A row inside a match is hidden")
    panel.header.search.setChecked(False)
    check(rebuilt() == 4, f"{len(made())} rows after the filter")

    # Expand All stops at its limit, and opens the upper levels first
    clock = QtCore.QElapsedTimer()
    clock.start()
    more("Expand All")
    print("Expand All:", clock.elapsed(), "ms")
    limit = blueslate_tree_panel.LIMIT
    check(limit <= len(made()) < 1.1 * limit, f"Expand All made {len(made())} rows")
    check(all(r.isExpanded() for r in made_for(f"Level{LEVELS - 3}Number0")), "An upper level is folded")
    count = len(made())
    blueslate_tree._panel.schedule()
    check(rebuilt() == count, f"{count} rows became {len(made())} after a rebuild")
    more("Collapse All")
    blueslate_tree._panel.schedule()
    check(rebuilt() == 4, f"{len(made())} rows after Collapse All")


run(main)
