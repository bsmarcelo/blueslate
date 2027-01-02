# SPDX-License-Identifier: LGPL-2.1-or-later
"""In Portuguese, all that Blueslate shows is translated and fits, settings keep their stored values, and a change of
the language takes effect at once."""
import os
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import box, box_commands, open_box, press, shown_groups  # noqa: E402

LANGUAGE = "Portuguese (Brazilian)"
TS = os.path.join(os.path.dirname(os.environ["BLUESLATE_TESTS"]), "..", "translations", "Blueslate_pt-BR.ts")
# English texts that have another translation
ENGLISH = {m.findtext("source") for c in ET.parse(TS).getroot().iter("context") for m in c.iter("message")
           if m.findtext("source") != m.findtext("translation")} if os.path.isfile(TS) else set()


def texts(widget):
    """{text: the widget} of what a widget and those inside it say, also in tooltips."""
    found = {}
    for w in [widget, *widget.findChildren(QtWidgets.QWidget)]:
        said = [w.toolTip(), w.windowTitle()]
        if isinstance(w, (QtWidgets.QLabel, QtWidgets.QAbstractButton)):
            said.append(w.text())
        if isinstance(w, QtWidgets.QLineEdit):
            said.append(w.placeholderText())
        if isinstance(w, QtWidgets.QGroupBox):
            said.append(w.title())
        if isinstance(w, QtWidgets.QComboBox):
            said += [w.itemText(i) for i in range(w.count())]
        if isinstance(w, QtWidgets.QTabBar) and w.objectName() != "RibbonTabs":    # FreeCAD's names of workbenches
            said += [w.tabText(i) for i in range(w.count())]
        if isinstance(w, QtWidgets.QMenu):
            said += [t for a in w.actions() for t in (a.text(), a.toolTip())]
        found.update({t.replace("\n", " "): w for t in said if t})
    return found


def check_translated(widget, where):
    check(len(ENGLISH) > 100, f"Only {len(ENGLISH)} texts to look for")
    left = sorted(ENGLISH & texts(widget).keys())
    check(not left, f"{where}: still in English: {left}")


def check_fits(widget, where):
    """No label, button or tab is narrower than its text."""
    cut = []
    for w in widget.findChildren(QtWidgets.QWidget):
        text = w.text() if isinstance(w, (QtWidgets.QAbstractButton, QtWidgets.QLabel)) else ""
        if w.isVisible() and text:
            wraps = isinstance(w, QtWidgets.QLabel) and w.wordWrap()
            if w.width() < w.minimumSizeHint().width() or wraps and w.height() < w.heightForWidth(w.width()):
                cut.append((text, w.width()))
    check(not cut, f"{where}: cut text: {cut}")


def panel():
    return mw().findChild(QtWidgets.QWidget, "FeatureTreePanel")


def page():
    return mw().findChild(QtWidgets.QDialog, "BlueslateSettings")


def button(kind):
    return page().findChild(QtWidgets.QDialogButtonBox).button(getattr(QtWidgets.QDialogButtonBox, kind))


def check_settings():
    trigger("Blueslate_Settings")
    wait_until(lambda: page() and page().isVisible(), "the settings page")
    check(page().windowTitle() == "Configurações do Blueslate", page().windowTitle())
    tabs = page().findChild(QtWidgets.QTabWidget)
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        wait(400)
        shot(f"settings{i}")
        check_translated(page(), f"Settings, page {i}")
        check_fits(page(), f"Settings, page {i}")
    tabs.setCurrentIndex(0)
    mode = page().findChild(QtWidgets.QWidget, "CompactMode")
    check([mode.itemText(i) for i in range(3)] == ["Automático", "Sempre", "Nunca"], "The modes aren't translated")
    for shown, value in (("Sempre", "Always"), ("Nunca", "Never")):
        mode.setCurrentText(shown)
        click(button("Apply"))
        wait(800)
        stored = param("Mod/Blueslate").GetString("CompactMode", "")
        check(stored == value, f"{shown} was stored as {stored!r}")
    page().findChild(QtWidgets.QWidget, "ShortcutKey").show_value("Ctrl+K")
    warning = page().findChild(QtWidgets.QWidget, "ShortcutKey").warning.text()
    check(warning.startswith("⚠ Já em uso por Busca de comandos."), warning)
    click(button("RestoreDefaults"))
    check(mode.currentText() == "Automático", mode.currentText())
    click(button("Ok"))
    wait(800)
    check(param("Mod/Blueslate").GetString("CompactMode", "none") == "none", "The default is stored")


def tooltips():
    return " ".join(i.toolTip(0) for i in rows())


def check_tree(body):
    tree = panel()
    names = [i.text(0) for i in rows()]
    for wanted in ("Material: não especificado", "Plano frontal", "Plano superior", "Plano direito", "Origem"):
        check(wanted in names, f"No {wanted!r} in {names}")
    check("Arraste para retroceder ou avançar a peça" in tooltips(), tooltips())
    check_translated(tree, "Feature tree")
    tree.header.filter.setText("plano")
    wait(300)
    check(tree.header.count.toolTip() == "3 encontrados", tree.header.count.toolTip())
    tree.header.filter.clear()
    wait(500)
    step = next(o for o in body.Group if o.isDerivedFrom("PartDesign::Pad"))
    tree.act.menu(row_point(row_of(step.Name)))
    menu = tree.act.open_menu
    wait(300)
    shot("tree-menu")
    check_translated(menu, "The menu of a feature")
    found = [a.text() for a in menu.actions()]
    check("Editar recurso" in found and "Retroceder até aqui" in found, f"The menu has {found}")
    menu.close()
    tree.more_menu()
    menu = next(m for m in tree.findChildren(QtWidgets.QMenu) if m.isVisible())
    wait(300)
    shot("more-menu")
    check_translated(menu, "More")
    menu.close()
    from freecad.Blueslate import reorder as blueslate_reorder
    from freecad.Blueslate import tree_actions as blueslate_tree_actions
    blueslate_tree_actions.suppress([step], True)
    check(App.ActiveDocument.UndoNames[0] == "Suprimir", f"{App.ActiveDocument.UndoNames}")
    App.ActiveDocument.undo()
    App.ActiveDocument.recompute()
    reason = blueslate_reorder.refusal(body.Origin, None)
    check(reason == "Só é possível mover recursos de um corpo.", reason)


def check_search():
    field = ribbon().findChild(QtWidgets.QLineEdit, "RibbonSearch")
    check(field.placeholderText() == "Buscar comandos  Ctrl+K", field.placeholderText())
    click(field)
    wait(300)
    listed = [field.model.item(i).text() for i in range(field.model.rowCount())]
    for wanted in ("Filete   (PartDesign)", "Abrir bancada: Part Design", "Faixa de opções   (Blueslate)",
                   "Modo compacto: Sempre   (Blueslate)", "Nada encontrado nas bancadas já abertas"):
        check(wanted in listed, f"The search doesn't list {wanted!r}")
    QTest.keyClicks(field, "filete")
    wait(400)
    shot("search")
    field.completer().popup().hide()
    field.leave()
    wait(300)


def check_box():
    open_box()
    wait(300)
    shot("box")
    found = box_commands()
    check("Novo esboço" in found and "Filete" in found, f"The shortcut box has {found}")
    press(Qt.Key_Escape)
    wait_until(lambda: not box(), "the shortcut box to close")


def check_language(wanted):
    """What is always on the screen, after the language was changed."""
    feature, more, group, menu = wanted
    wait(1500)
    tree = panel()
    found = (tree.header.title.text(), ribbon().findChild(QtWidgets.QToolButton, "RibbonMore").text(),
             shown_groups()[0].title, action("Blueslate_ToggleRibbon").text())
    check(found == (feature, more, group, menu), f"Shown: {found}, not {wanted}")


def main():
    doc = new_part()
    wait(800)
    shot("window")
    check_translated(ribbon(), "Ribbon")
    check_translated(blueslate_menu(), "View menu")
    check_tree(doc.Body)
    check_search()
    check_box()
    check_settings()                           # last, as nothing gives the main window the focus back in Xvfb
    first = shown_groups()[0].title
    check_language(("Recursos", "Mais", first, "Faixa de opções"))
    Gui.setLocale("English")
    check_language(("Features", "More", "Helper", "Ribbon"))
    check("Front Plane" in [i.text(0) for i in rows()], "The rows aren't in English")
    Gui.setLocale(LANGUAGE)
    check_language(("Recursos", "Mais", first, "Faixa de opções"))
    check("Plano frontal" in [i.text(0) for i in rows()], "The rows aren't in Portuguese again")


run(main)
