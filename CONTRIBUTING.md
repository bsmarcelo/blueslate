# Contributing to Blueslate

Bug reports and ideas are welcome as [issues](https://github.com/bsmarcelo/blueslate/issues). The rules for changes, the
traps already found, the code style and the commit format are in [AGENTS.md](AGENTS.md). They apply to people too.

## Set up

You need Git and Python 3.11 or later. To run the integration tests you also need FreeCAD 26.3, and on Linux without a
display, `xvfb-run`.

```bash
git clone https://github.com/bsmarcelo/blueslate
cd blueslate
```

## Build

`Blueslate.qss` and `icons/` in both theme folders are generated. To change them, edit `tools/overrides.qss` or
`tools/icons.py`, then run:

```bash
python3 tools/build.py
```

The first run downloads the FreeCAD files it needs into `.cache/`. Commit your change together with what it generates.

## Translate

Blueslate follows FreeCAD's language. Each language has one file, such as `translations/Blueslate_pt-BR.ts`. Edit it with
Qt Linguist or a text editor, and keep `{placeholders}` and `%n` as they are. To start a new language, use the code that
FreeCAD has for it:

```bash
python3 tools/translations.py --add de
```

Run the script again when you are done. It makes the `.qm` file that FreeCAD loads, for which it needs Qt's `lrelease`.
That also comes with `pip install pyside6-essentials`, as `pyside6-lrelease`.

## Test

```bash
python3 tests/run.py static
python3 tools/build.py --check
pipx run ruff==0.17.8 check
python3 tests/run.py smoke --freecad /path/to/freecad
python3 tests/run.py integration --freecad /path/to/freecad
```

`smoke` is a part of the integration tests that takes about 5 minutes. It also runs on every pull request. The
integration tests have run on Linux only.

## Open a pull request

1. Work on a branch, such as `fix/cut-workbench-tabs`.
2. Add changes that users will notice to `CHANGELOG.md` under **Unreleased**.
3. Commit as described in [AGENTS.md](AGENTS.md#commits).
4. Open the pull request and fill in the template. Say what you did not test.
