# SPDX-License-Identifier: LGPL-2.1-or-later
"""Blueslate's decisions and calculations that need neither FreeCAD nor Qt, so that tests can import them directly."""
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import NamedTuple

LOW, FLAT, STEP = 600, 460, 40                 # window heights for one row and for only the tabs, and the gap
ROOM, BACK = 600, 660                          # for the model: panels collapse below, and come back from


class Size(NamedTuple):
    width: float
    height: float


class Rect(NamedTuple):
    x: float
    y: float                                   # from the top, as in Qt
    width: float
    height: float


# compact mode ----------------------------------------------------------------
def choose(total: float, widths: Mapping[str, float], collapsed: Iterable[str]) -> set[str]:
    """The sides to collapse, of {name: width when open} from left to right.

    total is the width for the model and the panels together, and collapsed what is collapsed now. The widths count
    as open even then. Otherwise hiding a panel would make room, which shows it, which takes the room again.
    """
    found = set(collapsed) & set(widths)

    def room(names: set[str]) -> float:
        return total - sum(w for n, w in widths.items() if n not in names)
    while room(found) < ROOM and len(found) < len(widths):
        found.add(max((n for n in widths if n not in found), key=widths.get))
    for name in sorted(reversed(widths), key=widths.get):    # the last to go is the first to come back
        if name in found and room(found - {name}) >= BACK:
            found.discard(name)
    return found


def form(mode: str, narrow: bool, height: int, now: int) -> tuple[int, int]:
    """How much of the ribbon to show: 0 all of it, 1 one row, 2 only the tabs. `now` is what the height gave last."""
    low = 2 if height < FLAT + (STEP if now == 2 else 0) else 1 if height < LOW + (STEP if now else 0) else 0
    return low, 0 if mode == "Never" else max(low, int(narrow or mode == "Always"))


# the ribbon ------------------------------------------------------------------
def two_lines(text: str) -> str:
    """Split a label at the space that gives the narrowest result."""
    if len(text) <= 10 or " " not in text:
        return text
    cuts = [i for i, c in enumerate(text) if c == " "]
    cut = min(cuts, key=lambda i: max(i, len(text) - i - 1))
    return text[:cut] + "\n" + text[cut + 1:]


def short_name(name: str, workbench: str) -> str:
    """FreeCAD's English name of a toolbar, without the workbench in front of it."""
    for word in (workbench, "Part Design"):    # not in the middle, as in BIM's "3D/BIM Tools"
        name = name.removeprefix(word + " ")
    return name.removesuffix(" Features")


def put_behind(items: Iterable, name_of: Callable, moved: str, after: str) -> list:
    """The items, with the one named `moved` right behind the one named `after`, if both are there."""
    found = list(items)
    names = [name_of(i) for i in found]
    if moved in names and after in names:
        item = found.pop(names.index(moved))
        found.insert([name_of(i) for i in found].index(after) + 1, item)
    return found


def group_title(name: str, title: str, workbench: str, translated: Callable[[str], str] = str) -> str:
    """What a group of the ribbon is called. `name` is the toolbar's English name, and `title` what FreeCAD shows.
    `translated` gives Blueslate's own translation of a short name, or the same text if there is none.

    Only the English name is known well enough to take words out of it. A translated title just loses the workbench in
    front, which the tab shows already.
    """
    short = short_name(name, workbench)
    if title == name or translated(short) != short:
        return translated(short)
    return title.removeprefix(workbench + " ")


def fit_groups(widths: Sequence[Sequence[int]], room: int, give_back: bool) -> list[int]:
    """The level of each group, of its widths at every level. Level 0 is the largest form, and the last a drop-down.

    Groups shrink from the right, all by one level before any goes further. With `give_back`, a group gets its largest
    form again if there is room in the end: a wide group in a drop-down can leave room for others.
    """
    levels = [0] * len(widths)

    def total() -> int:
        return sum(w[level] for w, level in zip(widths, levels, strict=True))
    for level in range(1, max(map(len, widths), default=0)):
        for i in reversed(range(len(levels))):
            if total() <= room:
                break
            if widths[i][level] < widths[i][levels[i]]:
                levels[i] = level
    if give_back:
        for i, options in enumerate(widths):
            if total() - options[levels[i]] + options[0] <= room:
                levels[i] = 0
    return levels


# the camera ------------------------------------------------------------------
def reframe(size: float, pixel: float, view: Size, old: Rect, new_view: Size, new: Rect) -> tuple[float, float, float]:
    """(size, right, up): the camera's new size and how far it moves, to show in `new` what `old` showed.

    old and new are free rectangles in views of these sizes, and pixel is the length of a pixel now. The camera's size
    covers the view's shorter side S, so one pixel is u = size / S. Keeping the free area's shorter side showing the
    same length needs u' = u * min(w, h) / min(w', h'), and size' = size * (u' S') / (u S).
    """
    new_pixel = pixel * min(old.width, old.height) / min(new.width, new.height)
    new_size = size * (new_pixel * min(new_view)) / (pixel * min(view))

    def offset(rect: Rect, whole: Size) -> tuple[float, float]:    # from the view's centre, y upwards
        return (rect.x + rect.width / 2 - whole.width / 2, whole.height / 2 - rect.y - rect.height / 2)
    (ax, ay), (bx, by) = offset(old, view), offset(new, new_view)
    return new_size, ax * pixel - bx * new_pixel, ay * pixel - by * new_pixel
