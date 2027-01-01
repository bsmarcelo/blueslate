# SPDX-License-Identifier: LGPL-2.1-or-later
"""Restyle FreeCAD's own SVG icons to the Blueslate palette.

Colours are converted in OKLCH by hue family. The metadata in each SVG stays, because it holds the
author and licence. Changing any number or rule here changes the committed icons.
"""
import collections
import math
import pathlib
import re


def lin(c):
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055)**2.4


def gam(c):
    return 12.92 * c if c <= .0031308 else 1.055 * c**(1 / 2.4) - .055


def to(h):
    """#rrggbb as OKLCH."""
    r, g, b = [lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5)]
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b)**(1 / 3)  # noqa: E741  the usual name
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b)**(1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b)**(1 / 3)
    L = .2104542553 * l + .793617785 * m - .0040720468 * s
    a = 1.9779984951 * l - 2.428592205 * m + .4505937099 * s
    b = .0259040371 * l + .7827717662 * m - .808675766 * s
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def rgb(L, C, H):
    """OKLCH as linear RGB, which may be out of range."""
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l = (L + .3963377774 * a + .2158037573 * b)**3  # noqa: E741  the usual name
    m = (L - .1055613458 * a - .0638541728 * b)**3
    s = (L - .0894841775 * a - 1.291485548 * b)**3
    return [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
            -.0041960863 * l - .7034186147 * m + 1.707614701 * s]


def hexof(L, C, H):
    """OKLCH as #rrggbb, with the chroma lowered until the colour exists."""
    while C > 0 and not all(-.002 <= x <= 1.002 for x in rgb(L, C, H)):
        C -= .004
    return '#' + ''.join('%02x' % round(255 * gam(min(1, max(0, x)))) for x in rgb(L, max(C, 0), H))


def family(h):
    L, C, H = to(h)
    if C < .03 or L < .30:
        return None
    return ('blue' if 232 <= H < 290 else 'yellow' if 62 <= H < 118 else 'green' if 118 <= H < 175
            else 'teal' if 175 <= H < 232 else 'purple' if 290 <= H < 350 else 'red')


def recolour(h, dark, solo=False):
    L, C, H = to(h)
    if C < .03:                                     # greys and outlines
        if L < .35:
            return '#12151b' if dark else '#2b3240'
        return hexof(L, .012, 260)
    if L < .30:
        return '#12151b' if dark else '#2b3240'

    def t(mid, lo, hi):                             # flatten the glossy gradients
        return min(hi, max(lo, mid + (L - .62) * .55))
    # single-colour icon: accent, slate would look disabled
    if solo and (232 <= H < 290 or solo == 'redo' and 118 <= H < 175):
        return hexof(t(.66, .50, .80), .13, 256)
    if 62 <= H < 118:                               # yellow, material added -> accent blue
        return hexof(t(.64, .50, .78), .15, 256)
    if 118 <= H < 175:                              # green -> quiet green
        return hexof(t(.66, .48, .80), .115, 152)
    if 175 <= H < 232:                              # teal, views -> soft blue
        return hexof(t(.68, .50, .82), .12, 252)
    if 232 <= H < 290:                              # blue, existing solid -> slate
        return hexof(t(.66, .46, .86), .035, 260)
    if 290 <= H < 350:                              # purple
        return hexof(t(.64, .48, .78), .11, 295)
    return hexof(t(.68 if dark else .60, .50, .78), .13, 26)  # red, material removed / constraints -> coral


KEEP = re.compile(r'warning|critical|error|color|colour|texture|freecad|python|navigation|logo|IFC$|blender'
                  r'|user-input|flag|preselect', re.I)
SKIPDIR = re.compile(r'Stylesheets|pointers|Templates|Patterns|patterns|Symbols|/Tux/|/images/|TDTest|Tools/Shape'
                     r'|user-input|Sanity|/ui/|/Tests?/|Material/Resources')


def sources(src):
    """Candidate files for each icon name, from FreeCAD's `src` folder."""
    seen = {}
    files = [f for part in ('Gui', 'Mod') for f in (src / part).rglob('*.svg')]
    for f in sorted(files):
        # relative to src, so that where the checkout lives has no say
        p = '/' + f.relative_to(src).as_posix()
        if 'cons' not in p or SKIPDIR.search(p) or KEEP.search(f.stem):
            continue
        seen.setdefault(f.stem.lower(), []).append(f)
    return seen


HEX = re.compile(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b(?![\w-])')


def full(digits):
    h = digits.lower()
    return '#' + (h if len(h) == 6 else ''.join(c * 2 for c in h))


def convert(txt, dark, name=''):
    painted = re.sub(r'<metadata.*?</metadata>', '', txt, flags=re.S)
    fams = {family(full(x)) for x in HEX.findall(painted)} - {None}
    solo = (fams == {'blue'}
            or {'red', 'green', 'blue'} <= fams and re.search('axis|coordinate|lcs|placement|datum', name, re.I)
            or name in ('edit-redo', 'view-refresh'))
    if name == 'edit-redo':
        solo = 'redo'

    def sub(m):
        return recolour(full(m[1]), dark, solo)
    # only touch paint properties, never ids or url(#...)
    txt = re.sub(r'((?:fill|stroke|stop-color|color)\s*[:=]\s*["\']?)(#[0-9a-fA-F]{3,6})\b',
                 lambda m: m[1] + HEX.sub(sub, m[2]), txt)
    txt = re.sub(r'((?:fill|stroke|stop-color)\s*[:=]\s*["\']?)black\b',
                 lambda m: m[1] + recolour('#000000', dark), txt)
    return txt


Result = collections.namedtuple('Result', 'icons ambiguous')


def generate(src):
    """Return the icons as (file name, stem, source text), and the names skipped as ambiguous."""
    icons, ambiguous = [], []
    for stem, files in sources(pathlib.Path(src)).items():
        texts = {f.read_text(encoding='utf-8', errors='replace') for f in files}
        core = [f for f in files if '/Gui/Icons/' in f.as_posix()]
        if len(texts) > 1 and not core:             # same name, different drawings
            ambiguous.append(stem)
            continue
        f = (core or files)[0]
        icons.append((f.name, stem, f.read_text(encoding='utf-8', errors='replace')))
    return Result(icons, ambiguous)
