# Blueslate

A modern interface for FreeCAD 26.3: dark and light themes, matching icons, a ribbon, a feature tree in build order,
smooth zoom, and panels that don't cover the model.

![Blueslate Dark](docs/images/dark.png)

![Blueslate Light](docs/images/light.png)

> Early release (0.0.19), tested on Linux only. Try it on copies of important files first.

## Install

1. Download `Blueslate.zip` from the Releases page.
2. In FreeCAD's Python console, run `App.getUserAppDataDir()` to find your user data folder.
3. Unzip the `Blueslate` folder into the `Mod` folder there. Create `Mod` if it doesn't exist. The folder can have any
   name, but keep only one copy of Blueslate in `Mod`: two copies are not supported.
4. Restart FreeCAD and choose **Blueslate Dark** or **Blueslate Light** in Preferences > General > Theme.
5. Restart once more to load the icons. Changing theme later also needs a restart for the icons.

Applying the theme overwrites your 3D view, sketcher and editor colours. To keep them, use **Save as New** under
Preference Packs first.

To remove Blueslate, choose another theme, close FreeCAD and delete the folder.

## Features

Each feature can be changed or switched off in **View > Blueslate > Settings**. The ribbon and the feature tree also
have a switch in View > Blueslate, and `Ctrl+K` finds the others.

Blueslate is in English and Brazilian Portuguese, and follows FreeCAD's language. You can
[add another language](https://github.com/bsmarcelo/blueslate/blob/main/CONTRIBUTING.md#translate).

### Ribbon

Tabs switch workbench, and groups mirror the workbench's own toolbars, shrinking as the window gets narrower.
Press `Ctrl+K` to search commands. The commands of a workbench are found once you have opened it.

![Command search](docs/images/command-search.png)

- Hide a group in View > Toolbars, as usual. Toolbars moved to another edge stay as normal toolbars.
- Choose the tabs and their order in View > Blueslate > Settings, under Workbench Tabs.

### Shortcut box

Press `Shift+S` to open common commands at the pointer. They depend on what is open: a sketch, an assembly, or a part.

![Shortcut box in a sketch](docs/images/shortcut-box.png)

- Click a command, press its number, or use the arrow keys and `Enter`. `Escape`, `Shift+S` or a click outside closes it.
- It doesn't open while you type, including in the length field that FreeCAD shows after a line's first point.
- In Draft and BIM, `Shift+S` stays FreeCAD's Snap Lock, so the box doesn't open there.
- Change the key or the commands in View > Blueslate > Settings, under Shortcut Box. Each list can have up to 10
  commands.

### Selection toolbar

Click a face, edge, plane or sketch in the 3D view, and its usual next commands appear beside the click.

![Selection toolbar on a face](docs/images/selection-toolbar.png)

| Selection | Commands |
|---|---|
| One flat face | New Sketch, Pad, Pocket, Hole, Normal To (Align to Selection), Appearance |
| Edges, or other faces | Fillet, Chamfer, Measure |
| Plane | New Sketch, Normal To, Hide |
| Sketch | Edit Sketch, Pad, Pocket, Revolve |

- It shows only what can work there. Hole needs a face with round holes, Pocket needs a solid, and objects outside a
  body get no Part Design commands.
- A command makes the clicked object's body the active one. Pad, Pocket and Revolve use the whole sketch, unless you
  clicked a closed region.
- It fades when the pointer moves away, and closes when you press a key, turn or zoom the view, or select something else.
- It doesn't appear while a tool or a sketch is open, or for a selection made in the tree.

### Feature tree

Features appear in build order, with each sketch inside the feature that uses it. Drag the blue bar to roll a body back
or forward.

![Feature tree with the rollback bar](docs/images/feature-tree.png)

- `(-)` marks a sketch that is not fully constrained.
- Double-click edits, `F2` renames, and the eye shows or hides.
- Drag over several eyes to show or hide them together. `Escape` cancels.
- The search icon filters the features by name. The arrow leaves only the header. In a narrow panel, both are in the
  "…" menu.
- Expand All in the "…" menu, or `*` for the selected row, and the filter make up to 2,000 new rows at once. In a larger
  document the upper levels come first, and the arrows open the rest.
- For FreeCAD's own tree, use the "…" menu or View > Blueslate > Feature Tree.

Drag a feature to change its place in the body. A dashed line shows where it will land, and `Escape` cancels.

![A feature being moved, and one that can't be](docs/images/reorder.png)

- Sketches and planes that only this feature uses move with it.
- If a feature would come before something it needs, the pointer changes and a tooltip says why.
- One undo restores everything. If another feature would fail or lose its edge or face, Blueslate undoes the move itself
  and tells you.
- **Check the result.** A new order can change the shape even when nothing fails: a fillet that comes before a pocket is
  cut by it. Blueslate doesn't check other files that use the part.
- It doesn't work while a tool, a sketch or the filter is in use, between bodies, or below the rollback bar.
- To switch it off, use View > Blueslate > Settings.

### Panels

A tool's Tasks panel replaces the tree while it is open, and properties are a tab of the tree. This applies to panels
that share a side of the window. Fit All, Fit Selection and window resizing keep the model in the area that floating
panels leave free.

![Pad parameters in place of the tree](docs/images/pad-panel.png)

### Previews

While a tool is open, its preview shows what it does: blue adds material, coral removes it, amber keeps what two bodies
have in common, and purple is a fillet, chamfer or other dress-up. A fillet or chamfer that can't be made turns red.

### Navigation cube

The cube has the theme's colours. It is less transparent than FreeCAD's, so that its text stays readable. Your own
colours and opacity come back when you choose a FreeCAD theme. Its size, font and corner are never changed.

### Compact mode

In a window narrower than 1,100 px, the ribbon becomes one row of small icons, and panels that float at the left and
right get narrower, so that more room is left for the model. Your own widths come back when the window grows.

In a window lower than 600 px, the ribbon becomes one row too. Below 460 px, only the row with the workbench tabs stays.
Click the current tab to open its commands over the view, and again to close them. Another tab opens its own workbench.
They also close after a command, with `Escape` and with a click elsewhere.

![The commands open over the view in a low window](docs/images/low-window.png)

If less than 600 px would still be left for the model, the panels at one side collapse into a button in the corner of the
view. Click it to open them, and again to hide them. The view doesn't move.

![Collapsed panels in a 760 px window](docs/images/compact.png)
![The same window with the panel open](docs/images/compact-open.png)

- Choose Automatic, Always or Never in View > Blueslate > Settings. Always keeps the ribbon to one row at most.
- Floating side panels take 45% of the view's width at most, shared if there are panels at both sides, but each keeps at
  least 210 px. Docked panels don't change.
- If you drag a panel's edge in compact mode, that width stays until compact mode ends.
- Collapsed panels come back when 660 px would be left for the model. With panels at both sides, the wider side collapses
  first. Panels that you opened with the button stay open until you close them or the window is wide again.
- A tool such as Pad always shows its Tasks panel. When it closes, the panels are as they were before.
- Docked panels collapse too. Sides that use one of FreeCAD's own auto-hide modes are left alone.
- Switch Collapse Panels off in View > Blueslate > Settings to keep the panels open.

### Sketcher

![Editing a sketch in Blueslate Light](docs/images/sketch.png)

### Zoom

Scrolling zooms smoothly, and zooming out drifts towards the view centre. Adjust or switch off both in
View > Blueslate > Settings. The size of each step is FreeCAD's own: Preferences > Display > Navigation >
Zoom step.

### Icons

FreeCAD's icons are recoloured to match, and dialogs and message boxes get new ones.

![Dialog and message box icons](docs/images/dialog-icons.png)

- To keep FreeCAD's icons, delete the `icons` folder inside each theme folder of your installed copy.
- Folder and file icons, and the desktop's own file dialog, are left to the desktop.

## Known limitations

- Draft and BIM keep one extra toolbar row, and Spreadsheet keeps its own toolbar.
- After changing theme, features in documents that are already open can keep their old preview colours. Reopen the
  document to update them.
- In perspective view, Fit All can leave the model slightly off-centre.

## Customise

You can edit your installed copy. Installing a new version replaces your changes.

- Interface and preview colours: `Blueslate Dark/parameters/Blueslate Dark.yaml` (same for Light).
- 3D view, navigation cube, sketcher and editor colours: the `.cfg` file in each theme folder. Reapply the theme after
  editing it.
- Shapes and spacing: the "Blueslate" section at the end of `Blueslate.qss`.

To contribute a change to the stylesheet or the icons, edit `tools/` instead: `Blueslate.qss` and `icons/` are generated.
See [how to contribute](https://github.com/bsmarcelo/blueslate/blob/main/CONTRIBUTING.md).

## Credits and licence

LGPL-2.1-or-later, see `LICENSE`.

- `Blueslate.qss` extends FreeCAD's `FreeCAD.qss`.
- The recoloured icons are FreeCAD's own. Author and licence details remain in each SVG's metadata. The dialog and
  message box icons are original drawings.
- Palette values come from SolidCraft's built-in themes (MIT, see `LICENSE-MIT-palette`). None of its icons, logo or
  fonts are included.

Blueslate is not affiliated with or endorsed by FreeCAD, SolidCraft, SolidWorks or Fusion.
