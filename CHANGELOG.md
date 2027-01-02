# Changelog

All notable changes to Blueslate are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). Before 1.0.0, any version may change behaviour.

## [Unreleased]

### Changed

- Suppress and Unsuppress in the feature tree's menu are disabled while a tool or sketch is open, like Roll to Here
  (#142).
- The settings page opens faster once many workbenches are loaded, and the command search fills faster (#145).
- **Pocket** is a large button next to Pad in Part Design's ribbon. It was a small icon among those that remove material,
  and easy to miss. In narrower windows Additive Loft is a small icon instead (#155).

### Fixed

- Renaming a feature in the tree while a tool was open ended the tool's undo step, so that Cancel no longer took back
  what the tool had made. The change now belongs to the tool's step, and Cancel takes it back too (#142).
- An entry of the feature tree's menu, such as Rename, failed if the tree was rebuilt while the menu was open (#143).
- **Edit Sketch** on a feature now says in the Report view when the sketch can't be opened (#143).

## [0.0.20] - 2027-01-01

This version moves Blueslate's code to another folder. It was tested on Linux only, not on Windows or macOS.

### Changed

- Blueslate's code is now in `freecad/Blueslate/`, the layout that FreeCAD recommends, so that its modules can't clash
  with those of another add-on. Your settings stay. If you unzip it over an older version, the old `blueslate_*.py` files
  stay in Blueslate's folder. They do nothing, and you can delete them (#116).
- A macro of your own that imports one of Blueslate's modules must use the new names, such as
  `from freecad.Blueslate import ribbon` instead of `import blueslate_ribbon` (#116).
- If an older version of Blueslate starts from another folder, or was unzipped over a newer one, only the older one runs.
  The Report view names the folder to delete (#116).
- If Blueslate can't start because a file is missing, the Report view says so (#116).

## [0.0.19] - 2027-01-01

### Added

- `SECURITY.md` says how to report a security problem privately (#131).
- Blueslate can be translated, and is available in Brazilian Portuguese. It follows FreeCAD's language, also when you
  change it while FreeCAD runs (#114).
- The command search, the settings page and the shortcut box show FreeCAD's commands in its language. Their names used to
  be English (#114).

### Changed

- The feature tree makes the rows below a folded one only when you unfold it. Objects that are inside several others
  used to multiply the rows: 28 objects could give over 16,000. Expand All and the filter make up to 2,000 new rows at
  once (#106).
- Hiding, showing or renaming a feature no longer rebuilds the whole feature tree (#107).
- Blueslate uses much less processor time while FreeCAD is idle: about 0.1% of one core instead of 5% (#108).
- Dragging a feature stays smooth in a body with many features. Whether its edges allow a place is now checked when the
  pointer rests, and always again before the move. It could freeze FreeCAD for seconds (#109).
- Under one of FreeCAD's themes, Blueslate loads only its menu and what it has to clean up. The rest follows when you
  choose a Blueslate theme, without a restart (#103).
- If a part of Blueslate can't be loaded, the Report view says so and the parts that don't need it still work (#103).

### Fixed

- Blueslate no longer starts on FreeCAD versions before 26.3, which it doesn't support. Only its themes were held back
  there, and the rest of it ran (#97).
- If renaming, suppressing or hiding features in the feature tree fails, the document stays as it was. It used to keep
  part of the change, in an undo step that was never closed (#98).
- Renaming in the feature tree keeps "(-) " and "⚠ " in a name, as in "Plate (-) tolerance". The field shows the name
  alone, without the marks that the tree puts before it (#99).
- The feature tree never changes another document than the one it shows. If a document became active while you typed a
  name or had the tree's menu open, the change could go to a feature with the same internal name there (#100).
- Blueslate's switches can't be used under one of FreeCAD's themes, where they changed a setting without any visible
  effect. This affected the ribbon, the feature tree, reordering, the selection toolbar and the shortcut box (#102).
- If FreeCAD's theme was chosen while FreeCAD was closed, docked panels that One Panel at a Time had hidden are shown
  again. They used to stay hidden (#103).
- If a feature can't be opened from the feature tree, the Report view says why. Blueslate used to hide the error and
  open the feature in another way (#104).
- Smooth zoom and the selection toolbar no longer keep a record of every 3D view that was ever open (#105).
- A 3D view squeezed to no height or width no longer causes an error. The model is back in place once the view has room
  again (#105).

## [0.0.18] - 2027-01-01

### Fixed

- Opening a tool from the feature tree stays on the document. With docked panels it could jump to the Start page if that
  was still open, such as after a double-click on a Part Cut (#94).

## [0.0.17] - 2027-01-01

### Fixed

- Command search says "No match in the workbenches opened so far" when it finds nothing. It used to show nothing at all,
  also for commands that appear once you open their workbench (#72).

## [0.0.16] - 2027-01-01

### Fixed

- The dimensions of a sketch can be read on a part in Blueslate Dark. They are magenta instead of pale purple, blue-violet
  for reference dimensions, and orange for those from an expression. Apply the theme again to see them (#65).
- Command search gives the keyboard back. `Escape` empties and leaves it, and after `Escape` or a command, the focus
  returns to where it was, such as the length of a pad (#68).
- The ribbon and the feature tree keep their look when you apply a preference pack that was saved under one of FreeCAD's
  themes. Labels were cut in half and buttons lost their icons (#60).
- The ribbon keeps a row of its own after you move one of FreeCAD's toolbars. Toolbars that stay visible, such as
  Draft's, were put beside it after a restart or a change of workbench, and cut off at the window's edge (#67).
- Entries that can be opened have an arrow again in every list, such as the pages in Preferences, "Placement" in
  Properties, Edit Parameters and the material editor (#61).
- The mouse wheel over the workbench tabs scrolls them if they don't all fit. It used to mark another workbench without
  opening it (#69).
- The ribbon button that makes a sketch is labelled "New Sketch". It used to say "Create Datum", and so did the command
  search for its entries (#62).
- `Enter` in "Add a command" on the settings page adds the first match. It used to close the list without adding
  anything, or, without a match, to save and close the settings (#70).
- The settings say which command already uses the key you choose for the shortcut box. Before, the two took turns without
  a word (#71).
- The feature tree stays as it is when you edit a feature. Rows that a click on the model had unfolded folded up again,
  and rows that you had folded opened again around a selected feature (#66).
- Labels of two lines in the ribbon are whole. Letters such as g and p lost their tails, and with larger text in the
  system's settings more was cut (#63).
- A folded row of the feature tree is marked when a feature inside it failed, and its tooltip names the feature (#64).
- In a narrow window the ribbon shows only whole workbench tabs. The one at the edge was cut in the middle of its name,
  beside a torn edge, and the arrows that scroll the tabs could hardly be seen (#73).
- The ribbon calls a group of BIM "3D/BIM Tools", as FreeCAD does. It said "3D/ Tools", beside another group called
  "3D Tools" (#74).

## [0.0.15] - 2026-12-30

### Added

- In a narrow window, side panels collapse into a button when they would leave less than 600 px for the model. Click the
  button to open and close them. Panels still open for tools, and come back when the window grows. Switch it off with
  Collapse Panels in View > Blueslate > Settings.
- The feature tree has a collapse arrow that leaves only its header, and a More menu with Expand All, Collapse All,
  FreeCAD's Own Tree and Settings. While the panel floats, clicks below the collapsed header reach the model.
- The feature tree marks the sketch or feature that is open for editing.
- Drag over the eyes in the feature tree to show or hide several features. One undo takes it back, and Escape cancels.
- The search of the feature tree says how many features match.
- In a window lower than 600 px, the ribbon becomes one row of small icons. Below 460 px only its tabs stay: click one to
  open its groups over the view, and again to close them. Compact Mode switches this off.

### Changed

- A floating feature tree is a card with rounded corners and a solid background, so it stays readable over the model.
- The filter of the feature tree opens in the header with the search icon and closes with Escape. The button for
  FreeCAD's own tree moved into the More menu.
- Selected rows of the feature tree have a bar in the accent colour.

### Fixed

- The model could end up beside the middle of the free area when the window was resized with a panel floating at the
  right, if FreeCAD was late to move that panel.

## [0.0.14] - 2026-12-30

### Added

- All settings are on one page, View > Blueslate > Settings. The workbench tabs, and the key and commands of the shortcut
  box, no longer need the parameter editor.

### Changed

- View > Blueslate has only Ribbon, Feature Tree and Settings. The other switches are on the settings page. The command
  search still finds them, and keys that you gave them still work. Zoom Settings is part of the page.

## [0.0.13] - 2026-12-30

### Fixed

- Command search lists the entries of a group, such as Draw Style: Wireframe or Array Tools: Polar Array. Before, it
  had one entry for the group, which always ran the first ([#47](https://github.com/bsmarcelo/blueslate/issues/47)).

## [0.0.12] - 2026-12-30

### Changed

- Blueslate's entries in the View menu are now together in one submenu, View > Blueslate.

### Fixed

- Command search turns a switch, such as Shortcut Box, off and on again, and its tick in the menu follows
  ([#42](https://github.com/bsmarcelo/blueslate/issues/42)).
- Command search lists the three choices of Compact Mode. Before, it had one entry that always chose Automatic
  ([#43](https://github.com/bsmarcelo/blueslate/issues/43)).

## [0.0.11] - 2026-12-30

### Fixed

- Every press of `Delete` in the feature tree works, not only every second one
  ([#35](https://github.com/bsmarcelo/blueslate/issues/35)).
- `Space` in the feature tree hides or shows the selected rows, not the whole body
  ([#36](https://github.com/bsmarcelo/blueslate/issues/36)).

## [0.0.10] - 2026-12-29

### Fixed

- Bodies, variable sets and spreadsheets stay in the feature tree when a drawing, a link, a shape binder or an
  expression uses them ([#16](https://github.com/bsmarcelo/blueslate/issues/16)).
- The ribbon follows Size of toolbar icons in Preferences. The medium size looks as before
  ([#24](https://github.com/bsmarcelo/blueslate/issues/24)).
- Document tabs keep their close buttons while the ribbon is on, and after switching it off or choosing a FreeCAD theme
  ([#17](https://github.com/bsmarcelo/blueslate/issues/17)).
- Hide, Show, Suppress, Unsuppress and Appearance in the feature tree's menu apply to every selected row, not only the
  one under the pointer ([#18](https://github.com/bsmarcelo/blueslate/issues/18)).
- Switching the feature tree on or off no longer brings the Start page to the front
  ([#19](https://github.com/bsmarcelo/blueslate/issues/19)).
- Blueslate's entries in the View menu keep the same order at every start
  ([#20](https://github.com/bsmarcelo/blueslate/issues/20)).
- The rollback bar can be dropped in the empty space below the feature tree to roll to the end
  ([#21](https://github.com/bsmarcelo/blueslate/issues/21)).
- Tooltips and messages of the feature tree show names with `<` and `>` in full
  ([#22](https://github.com/bsmarcelo/blueslate/issues/22)).
- FreeCAD's own toolbars no longer flash under the ribbon when a workbench or a sketch opens
  ([#23](https://github.com/bsmarcelo/blueslate/issues/23)).

## [0.0.9] - 2026-12-29

### Changed

- The navigation cube has the theme's colours, and its text is easier to read. Apply the theme again in Preferences to
  get this. Your own cube colours and opacity come back when you choose a FreeCAD theme.

## [0.0.8] - 2026-12-29

### Added

- Reorder features by dragging them in the feature tree. Blueslate refuses a move that would put a feature before
  something it needs, and says why. One undo restores the old order. View > Reorder by Dragging switches it off.

## [0.0.7] - 2026-12-29

### Fixed

- Clicking, scrolling or turning the view just after a second document opened or closed, or after a resize, could leave
  the model displaced and at another zoom.
- In a 3D view that is taller than wide, the model wasn't centred beside a floating panel.

## [0.0.6] - 2026-12-29

### Added

- Selection toolbar: click a face, edge, plane or sketch in the 3D view, and the usual next commands appear beside it.
  View > Selection Toolbar switches it off.

## [0.0.5] - 2026-12-29

### Added

- Compact mode for windows narrower than 1,100 px: a one-row ribbon and narrower floating panels. Choose Automatic,
  Always or Never in View > Compact Mode. Your own panel widths come back when the window grows, also after a restart.

### Fixed

- The model could end up off-centre or at another zoom when the window was resized again while the view was still moving.

## [0.0.4] - 2026-12-29

### Added

- Shortcut box: `Shift+S` opens common commands for the sketch, assembly or part at the pointer. Switch it off in
  View > Shortcut Box. In Draft and BIM the key stays FreeCAD's Snap Lock.

## [0.0.3] - 2026-12-29

### Added

- `AGENTS.md`, with instructions for coding agents, and this changelog.
- An add-on icon, and the maintainer and web addresses that FreeCAD's Addon Manager shows.

### Changed

- The preview of an open tool uses the theme's colours instead of FreeCAD's bright ones: blue adds material, coral
  removes it, amber keeps what two bodies have in common, and purple is for fillets, chamfers and other dress-ups.

### Fixed

- Icons now load when the add-on's folder has a name other than `Blueslate`.

## [0.0.2] - 2026-12-29

### Added

- Screenshots in the README.

### Fixed

- Workbench tabs could be cut off in the ribbon even when there was room.
- The Properties panel could draw over the feature tree after closing a tool.
- Command search results were too close together.

## [0.0.1] - 2026-12-29

First release, for FreeCAD 26.3.

### Added

- Dark and light themes for the interface, 3D view, sketcher and Python editor.
- 1,483 recoloured FreeCAD icons, and new icons for dialogs and message boxes.
- Ribbon with workbench tabs, labelled tool groups that adapt to the window width, and command search (`Ctrl+K`).
- Feature tree in build order, with sketches inside the features that use them and a rollback bar.
- Smooth zoom, with an adjustable drift to the view centre when zooming out.
- One panel at a time: a tool's Tasks panel replaces the tree, and properties are a tab.
- Fit All, Fit Selection and window resizing keep the model beside floating panels.
