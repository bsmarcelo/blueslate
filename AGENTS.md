# Instructions for coding agents

Blueslate is a FreeCAD 26.3 add-on: two themes, a recoloured icon set and Python code that adds a ribbon, a feature
tree, reordering by dragging, a shortcut box, a selection toolbar, compact mode, smooth zoom and panel handling. It runs
inside FreeCAD's own process, so a mistake here can crash the user's session and lose work. Prefer small, tested changes.

## Layout

| Path | What it is |
|---|---|
| `package.xml` | Add-on metadata. The version appears three times. |
| `freecad/Blueslate/` | The code, as the package `freecad.Blueslate`. `freecad/` must not get an `__init__.py`: every add-on has a part of it |
| `InitGui.py` | Does nothing, and stays until 1.0.0. It replaces the one of 0.0.19 and older when a new version is unzipped over an old one |
| `Blueslate Dark/`, `Blueslate Light/` | One theme each: `.cfg` (preferences), `parameters/*.yaml` (interface colours), `Blueslate.qss`, `icons/`, `blueslate_images/`, `pre.FCMacro` (runs before the theme is applied) |
| `translations/` | One `.ts` file for each language, which translators edit, and the `.qm` file that FreeCAD loads |
| `resources/` | The add-on's own icon, named in `package.xml` |
| `docs/images/` | Screenshots used by the README |
| `tools/` | `build.py` and `icons.py` generate files, `overrides.qss` is Blueslate's part of the stylesheet, `fetch_freecad.py` gets FreeCAD's sources, `translations.py` collects the texts, `release_notes.py` checks a release |
| `tests/` | `static/` needs no FreeCAD, `integration/` runs inside it, `run.py` runs either |
| `.github/` | Workflows and templates |

The modules in `freecad/Blueslate/`:

| Path | What it is |
|---|---|
| `__init__.py` | Empty. FreeCAD imports it before there is an interface, and also without one |
| `init_gui.py` | Entry point. Runs `start.py`, and reports an error, which FreeCAD wouldn't |
| `start.py` | Loads each feature when a Blueslate theme is active or gets chosen, runs its `update()`, points FreeCAD at the theme's icons, and cleans up under a stock theme |
| `ribbon.py` | Ribbon, workbench tabs, command search, position of the document tabs |
| `tree.py` | Feature tree: putting it in place of FreeCAD's own, and listening to changes. `tree_*.py` are its parts |
| `reorder.py` | Moving a feature in its body: whether it is safe, the move, and undoing it. The tree does the dragging |
| `zoom.py` | Smooth zoom and drift to the view centre |
| `shortcuts.py` | Shortcut box: its key, its command sets and the palette |
| `selection.py` | Selection toolbar: which commands suit a selection, and when it opens and closes |
| `compact.py` | Compact mode: when it is on, the form of the ribbon, the width of floating panels, and which sides collapse |
| `collapse.py` | Collapsing the panels at one side into a button. Compact mode decides when, in `choose` |
| `cube.py` | Gives the user's own navigation cube back under a stock theme |
| `menu.py` | Blueslate's submenu in the View menu, with its entries in a fixed order |
| `settings.py` | The settings page, and what must run when a setting changes |
| `prefs.py` | The settings as they are stored: defaults, limits, reading and writing, and whether a Blueslate theme is active. Imports no other module |
| `commands.py` | All commands. They exist under any theme, but are disabled under a stock one |
| `panels.py` | One panel at a time, fitting the model beside floating panels |
| `logic.py` | Decisions and calculations without FreeCAD or Qt, which the static tests import. The only module with type hints |
| `tree_outline.py` | What the tree shows of a document, read without making any row |
| `tree_rows.py` | The rows of the tree: how they look, and all dragging |
| `tree_actions.py` | What the tree does to the document, and its menu |
| `tree_header.py` | The header of the tree's panel: the names of the tabs, the search field and the buttons |
| `tree_panel.py` | The tree's panel: making and filtering the rows, and the Properties tab |
| `text.py` | Loads the translations, and has the short names of the ribbon's groups and FreeCAD's translated names of commands |
| `window.py` | FreeCAD's floating panels, docks and 3D views, remembered so that the modules don't search the whole window several times a second |

## Generated files

`tools/build.py` writes `Blueslate.qss` and `icons/` in both theme folders. Never edit them by hand; change `tools/` and run
the build. Everything else is maintained by hand. Commit a change in `tools/` together with what it generates.

`tools/translations.py` brings the `.ts` files up to date with the code and makes the `.qm` files from them. Run it after
any change to a text, and translate what it reports as missing: the static tests want every language complete.

## Rules

1. **Edit `tools/overrides.qss`, then run the build.** It joins FreeCAD's own `FreeCAD.qss`, unchanged, and our part into
   both copies of `Blueslate.qss`. Colours belong in the YAML files, never in the stylesheet.
2. **Keep the FreeCAD commit in `tools/fetch_freecad.py` pinned.** Moving it changes the icons and the stylesheet, so
   review what the build changes.
3. **Every `@Parameter` used in the stylesheet must exist in both YAML files.** Our own start with `Blueslate`.
4. **Everything must be reversible.** Switching to a stock theme restores FreeCAD's toolbars, tree, panels, document tabs
   and icons. Any new feature needs an off switch on the settings page and must clean up after itself.
5. **Run only under a Blueslate theme.** Each module's `update()` checks `themed()`; keep that pattern. A new feature
   goes into `FEATURES` in `start.py`, and into `NOTES` there if it stores something to give back later.
6. **Don't change the user's documents** except through an explicit action, inside a transaction so that undo works.
7. **No new dependencies.** Use what FreeCAD ships. Import Qt from `PySide`, not `PySide6`.

## Texts

- Everything a user reads goes through `translate("Blueslate", "...")`, where it is shown. Texts in a constant are marked
  with `QT_TRANSLATE_NOOP` and translated when shown, because the language can change while FreeCAD runs.
- The text is a plain string, never an f-string, or nobody can find it: `translate("Blueslate", "{feature} has an
  error.").format(feature=...)`. Use whole sentences, because other languages order words differently.
- For a number, use `%n` and pass it as the fourth argument: `translate("Blueslate", "%n found", "", count)`.
- A command's texts are marked with its full name as context, as FreeCAD looks them up there.
- Never store or compare a translated text. Stored values such as "Automatic" stay English.
- Errors in the Report view stay English, so that they can be searched for and reported.
- FreeCAD sends `LanguageChange` to widgets. Those that stay open set their texts again in `changeEvent`.

## Traps already found

- `Command.getInfo()` gives FreeCAD's English texts. Use `command_title` in `ribbon.py`.
- Calling `isActive()` on every command crashes FreeCAD. Read `Command.getAction()[0].isEnabled()` instead.
- Scroll events sent with `sendEvent` must go to the 3D viewer (`viewport.parentWidget()`). Qt passes only real scrolls
  on from the viewport.
- Sending events to a view while its document closes crashes FreeCAD. Timers and animations must stop in
  `slotDeletedDocument`.
- Don't move the Tasks widget out of its dock. FreeCAD looks it up there when a tool opens.
- FreeCAD shows the property view again when a tool closes. It lives inside a page widget for that reason.
- The tree can be in the combined Model panel (a `QSplitter`) or in a separate Tree View (a `QGridLayout`). Panels can
  be docked or floating. Handle all of them.
- Toolbars are squeezed to zero size, not hidden: FreeCAD saves toolbar visibility and uses it for sketch mode.
- `Gui.activeWorkbench().name()` raises `AttributeError` while the workbench is changing. Wait for the event loop.
- `Command.getAction()` is empty until a workbench has shown the command. Part Design's commands don't even exist until
  `PartDesignGui` is imported.
- `Shift+S` is Snap Lock once Draft or BIM has loaded. `S` alone waits for a second key while `S, B` is possible.
- A held key repeats. A widget that closes on `Escape` must keep the focus until the key is up, or the sketch gets the
  next press and cancels the drawing. Test keys on the window, because `QTest` on a widget hides this.
- A floating panel's width belongs to FreeCAD: it ignores `resize()`, and saves every change as the user's own. Emit
  `dragMove` on its `OverlaySizeGrip`, and keep the earlier width yourself. Don't send the grip mouse events: FreeCAD
  passes them through a see-through panel when the pointer is over it.
- FreeCAD shows a hidden floating panel again after every resize, change of focus and tool. Hide it in its `Show` event,
  before it is drawn. Never use `toggleViewAction()` for it, which changes the saved layout.
- Changing the workbench stores which panels are visible now, and so does closing the window. `mainWindowClosed` comes
  just before that, but not after a crash, so also keep a list of the docked panels that you hid.
- Beside the Start page, or without a document, FreeCAD hides floating panels itself unless they have the focus.
- A panel floating at the right moves about 200 ms after a resize. Until then its place is wrong.
- FreeCAD makes a floating panel solid when the pointer rests on it, and its empty parts then swallow clicks. Cut them
  out with `setMask` on the `OverlayTabWidget`, and clear the mask when the panel hides.
- FreeCAD's stylesheet makes everything in a floating panel see-through. A widget that must stay solid paints itself.
- The actions of a command group are on the group's command. `getAction()` of its members is empty.
- Part Design's commands are enabled whenever a document is open. They show an error dialog if the selection is outside
  the active body, so call `setActiveObject("pdbody", ...)` first.
- A click on a sketch selects one edge or point. Pad then fails, so select the whole sketch first.
- FreeCAD links a moved fillet to its new base by edge *name*, which can lose the edge or take another one. Find edges
  and faces again by where they are, one feature at a time, and compare afterwards.
- `recompute()` handles events, so timers run in the middle of a change. Don't rebuild a widget then.
- `openTransaction` commits the step that is open, such as a tool's, and Cancel then takes nothing back. Change the
  document through `undo_step` in `tree_actions.py`. `HasPendingTransaction` is false while a step is only booked.
- A `QTreeWidgetItemIterator` that Python drops before its end crashes the next `clear()`. Walk through the children.
- `Shape.BoundBox` depends on the mesh drawn on the screen. Compare shapes with `optimalBoundingBox(False)`.
- `getPointOnScreen` is wrong in a view that is taller than wide. `screen_point` in `harness.py` corrects it.
- Toolbars with custom widgets, such as Draft's tray, can't be mirrored in the ribbon and must stay visible.
- Once a toolbar was dragged, FreeCAD's `Mod/Tux/PersistentToolbarsGui.py` adds all toolbars again whenever that workbench
  opens, and once at start-up without a signal. Those it hasn't saved, such as the ribbon, end up in the last row.
- A tab bar's width depends on the current tab, which is bold. Call `updateGeometry()` when it changes.
- Setting the `Theme` preference changes only the interface. Apply the theme in Preferences to test 3D view colours.
- A Part Design feature takes its preview colour from the theme when it is made or loaded. Changing the theme doesn't
  update it, so test preview colours on a new or reopened document.
- What a `.cfg` sets stays under a theme that doesn't set it. FreeCAD runs the theme's `pre.FCMacro` just before it
  applies the `.cfg`, which is the time to save the user's values. An error there stops the theme.
- `Get...` of a parameter needs a default and can't tell whether it is set. Ask with two defaults and compare.
- Icons load at start-up, so icon changes need a restart.
- The add-on's folder can have any name, so `ROOT` in `start.py` comes from the module's own path. FreeCAD resolves
  symbolic links before it imports the package, which still gives a valid icon folder.
- FreeCAD hides an `ImportError` while it starts `init_gui.py`. Ours catches every error and prints it.
- FreeCAD runs the `InitGui.py` of every add-on before any `init_gui.py`. Unzipping over an old version keeps the files
  that the new one doesn't have, so the old modules, `blueslate_*.py`, can still be there, and even run.
- FreeCAD doesn't add the external icon folder to Qt's `icons:` search path. It looks the files up itself.

FreeCAD's source is the reference for its behaviour. Check tag `26.3` rather than relying on memory.

## Checking a change

```bash
python3 tests/run.py static          # seconds, no FreeCAD needed
python3 tools/build.py --check       # the generated files match their sources
uvx ruff@0.17.8 check                # or pipx run ruff==0.17.8 check
python3 tests/run.py smoke           # FreeCAD 26.3, about 7 minutes
python3 tests/run.py integration     # all scenarios
```

`run.py` looks for `freecad` on `PATH`; otherwise pass `--freecad PATH` or set `FREECAD`. It gives each scenario a new
temporary profile, never the user's own, and uses `xvfb-run` when there is no display (`--headless` forces it). `-k NAME`
runs some scenarios, `--keep` keeps their logs and screenshots in `tests/output/`. Without a system install,
`micromamba create -n freecad -c conda-forge freecad=26.3 python=3.12` needs about 5 GB.

Every pull request runs these, but for the full integration tests, which run once a week and on demand. `pyproject.toml`
has Ruff's rules and its version. Its limit for complexity is today's highest value: lower it when you can, and never
raise it. Don't let Ruff reformat the code.

A change in behaviour needs a scenario in `tests/integration/` and an entry in `SCENARIOS` in `tests/run.py`. A scenario
calls `run(main)` from `harness.py`. Never weaken a test to make it pass.

- The tests import `QtTest` from `PySide6`, because FreeCAD's `PySide` has none. The add-on never does.
- A real scroll needs `QTest.wheelEvent` on the main window's `windowHandle()`, aimed at empty space in the 3D view.
- Move the real pointer to where a test clicks, as `click` in `harness.py` does. FreeCAD drops a press while the pointer
  is over an empty part of a floating panel, even if the event goes to another widget.
- A rebuild deletes the feature tree's rows, so don't keep one across a wait.
- The feature tree makes the rows below a folded one only when it is unfolded. `rows` and `row_of` in `harness.py` make
  all of them first. In the add-on, ask `Outline` about objects that may have no row.
- Most commands do nothing until a document is open, also when a test triggers them.
- `pivy` is often missing. Read the camera with `view.getCamera()`.

To try a change by hand, use a throwaway profile:

```bash
export FREECAD_USER_HOME="$(mktemp -d)"
mkdir -p "$FREECAD_USER_HOME/Mod"
ln -s "$PWD" "$FREECAD_USER_HOME/Mod/Blueslate"
freecad
```

Before calling a change done, check what applies:

- Both themes, and a restart
- Combined Model panel, separate panels, docked and floating
- Sketch editing and a tool's Tasks panel open, then closed
- A narrow window, about 760 px wide
- FreeCAD starting in different workbenches
- Each switch in View > Blueslate and on the settings page off and on, then a stock theme and back
- Closing a document while something is animating
- No `Traceback` in FreeCAD's output

Reproduce a bug before fixing it, and confirm that the same steps pass afterwards. Look at a screenshot for anything
visual. Say plainly what was not tested; so far that is Windows, macOS and physical touchpads.

## Code style

- Python 3.11, four spaces, lines up to 120 characters, `snake_case`, classes in `CamelCase`
- Each module starts with `# SPDX-License-Identifier: LGPL-2.1-or-later` and a docstring saying what it does
- Comments explain why, not what
- A module uses only the public names of another, and imports never go in a circle. `listeners` tells the importing
  module that something changed
- Interface text in English, short, in sentence case. Menu entries use title case, like FreeCAD's.
- Preferences live in `BaseApp/Preferences/Mod/Blueslate`. A setting has its default in `prefs.py` and nowhere
  else. Use `read` and `write` there, which store a default as no value.

## Licences and names

- The code and stylesheet are LGPL-2.1-or-later. Icons derived from FreeCAD keep their metadata; don't strip it.
- Don't copy icons, logos or artwork from SolidCraft, SolidWorks, Fusion or other products, and don't use their names or
  marks as if Blueslate were theirs. SolidCraft's licence covers its icons separately from its code.
- Credit new third-party material in the README, with its licence file.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/), always with a title and a description:

```text
<type>(<scope>): <title>

<description>

<footer, only if needed>
```

- **Title:** imperative, lower case, no full stop, 72 characters at most including the type and scope.
- **Description:** required. Say what was wrong or missing, and why this change solves it. Wrap at 72 characters. Say
  what was tested, and what was not.
- **Footer:** `Closes #12` for an issue, or `BREAKING CHANGE: ...` for a breaking change.

| Type | Use it for |
|---|---|
| `feat` | A new feature the user can see |
| `fix` | A bug fix |
| `style` | Colours, icons or spacing of the themes, with no change in behaviour |
| `refactor` | Code changes with no visible effect |
| `perf` | Faster, same behaviour |
| `docs` | README, changelog, `AGENTS.md`, screenshots |
| `test` | Tests only |
| `build` | Packaging and generation scripts |
| `ci` | GitHub Actions |
| `chore` | Anything else, such as `.gitignore` or a release |

Scopes: `ribbon`, `tree`, `zoom`, `panels`, `theme`, `icons`. Leave the scope out if the change covers several.

A breaking change is one that loses a user's setting, removes a feature or drops a FreeCAD version. Mark it with `!`
before the colon and a `BREAKING CHANGE:` footer.

Example:

```text
fix(ribbon): keep the last workbench tab visible

The current tab is bold, so the width of all tabs depends on which one
it is. Qt kept the width from start-up and cut the last tab when a wider
one became current. The tab bar now asks for room again on every change.

Tested by starting FreeCAD in five workbenches and switching between
them. Not tested on Windows or macOS.
```

How to commit:

1. Work on a branch named `<type>/<short-topic>`, such as `fix/cut-workbench-tabs`. Don't commit to `main` directly.
2. Run the checks above.
3. Add user-visible changes to `CHANGELOG.md` under **Unreleased**, in the same commit.
4. Stage the files by name and read `git diff --staged`. Leave out unrelated changes.
5. Make one commit per topic. If the title needs "and", split it.
6. Commit with the title and description as separate arguments, or in an editor:
   `git commit -m "<title>" -m "<description>"`

Don't push, tag, publish or rewrite pushed history unless the maintainer asks.

## Releases

To release version `X.Y.Z`:

1. Set the version in all three places in `package.xml`, and in the README's "Early release" note.
2. In `CHANGELOG.md`, rename **Unreleased** to `[X.Y.Z] - YYYY-MM-DD` and add a new empty **Unreleased** section.
3. Update the screenshots if the interface changed.
4. Run all the checks above.
5. Commit as `chore: release X.Y.Z`, then tag `vX.Y.Z`.
6. Push the tag. The release workflow checks the versions, builds `Blueslate.zip` and makes a draft release with the
   changelog section as its description, marked as a pre-release below 1.0.0.
7. Read the draft, then publish it.
