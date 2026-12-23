#!/usr/bin/env python3
"""Draw the ZunoOS app icons.

Every app icon follows one grid, as on macOS: a 1024 canvas, an 824-unit
rounded square ("squircle", a superellipse) with a soft shadow, a gradient
and one simple glyph lit from above. All artwork here is original.

  python3 assets/icons/make_icons.py OUT_THEME_DIR

writes OUT_THEME_DIR/index.theme and the SVGs. SVG features are limited to
what Qt's SVG renderer draws: paths, gradients, opacity; no filters.
"""
import math
import sys
from pathlib import Path

S = 1024
T0, T1 = 100, 924          # tile edges
C = S / 2


def squircle(x0=T0, y0=T0, x1=T1, y1=T1, n=5.0, steps=160):
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        x = cx + rx * math.copysign(abs(c) ** (2 / n), c)
        y = cy + ry * math.copysign(abs(s) ** (2 / n), s)
        pts.append(f'{x:.1f},{y:.1f}')
    return 'M' + ' L'.join(pts) + ' Z'


def squircle_x(y, n=5.0):
    """Left and right x of the tile edge at height y."""
    r = (T1 - T0) / 2
    v = min(1.0, abs(y - C) / r)
    dx = r * (1 - v ** n) ** (1 / n)
    return C - dx, C + dx


def ground(points, n=5.0, steps=240):
    """Fill from a skyline down to the tile's rounded bottom edge.
    points run left to right; the first and last x are moved onto the edge."""
    (_, yl), (_, yr) = points[0], points[-1]
    pts = [(squircle_x(yl)[0], yl)] + points[1:-1] + [(squircle_x(yr)[1], yr)]
    r = (T1 - T0) / 2
    arc = []
    for i in range(steps + 1):                    # right edge, down, round the bottom, up the left
        t = math.pi * i / steps
        c, s_ = math.cos(t), math.sin(t)
        x = C + r * math.copysign(abs(c) ** (2 / n), c)
        y = C + r * abs(s_) ** (2 / n)
        if (x >= C and y > yr) or (x < C and y > yl):
            arc.append((x, y))
    return 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts + arc) + ' Z'


def grad(gid, top, bottom, x1=0, y1=T0, x2=0, y2=T1):
    return (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>')


def tile(top, bottom, glyph, defs=''):
    shadow = ''.join(
        f'<path d="{squircle(T0 - g, T0 + dy, T1 + g, T1 + dy + g)}" fill="#000" opacity="{o}"/>'
        for dy, g, o in ((4, 2, .10), (12, 6, .07), (22, 12, .045)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">'
            f'<defs>{grad("bg", top, bottom)}'
            f'{grad("sheen", "#ffffff", "#ffffff")}{defs}</defs>'
            f'{shadow}<path d="{squircle()}" fill="url(#bg)"/>'
            # a faint lighter band at the top and a hairline edge give depth
            f'<path d="{squircle(T0, T0, T1, T1)}" fill="none" stroke="#000" stroke-opacity=".10" stroke-width="3"/>'
            f'{glyph}</svg>\n')


def gear(cx, cy, r_out, r_in, teeth, tooth=0.42):
    pts = []
    for k in range(teeth):
        a = 2 * math.pi * k / teeth
        w = math.pi / teeth
        for ang, r in ((a - w * (1 - tooth * .55), r_in), (a - w * tooth * .55, r_out),
                       (a + w * tooth * .55, r_out), (a + w * (1 - tooth * .55), r_in)):
            pts.append(f'{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}')
    return 'M' + ' L'.join(pts) + ' Z'


ICONS = {}

ICONS['zuno-files'] = tile('#62C6FF', '#1F6FE0',
    '<defs>' + grad('f1', '#ffffff', '#d4e7ff', 0, 360, 0, 740) + '</defs>'
    '<path d="M250 300 Q250 270 280 270 H440 Q462 270 476 290 L500 322 H744 Q774 322 774 352 V420 H250 Z" fill="#cfe5ff"/>'
    '<path d="M234 392 Q234 362 264 362 H760 Q790 362 790 392 V706 Q790 740 756 740 H268 Q234 740 234 706 Z" fill="url(#f1)"/>'
    '<rect x="234" y="392" width="556" height="10" fill="#ffffff" opacity=".9"/>'
    '<path d="M234 650 H790 V706 Q790 740 756 740 H268 Q234 740 234 706 Z" fill="#1F6FE0" opacity=".08"/>')

ICONS['zuno-terminal'] = tile('#45454c', '#141417',
    '<rect x="170" y="190" width="684" height="644" rx="54" fill="#0b0b0d" opacity=".55"/>'
    '<polyline points="300,400 410,490 300,580" fill="none" stroke="#f2f2f2" stroke-width="46" stroke-linecap="round" stroke-linejoin="round"/>'
    '<rect x="460" y="560" width="190" height="42" rx="21" fill="#7CE38B"/>')

ICONS['zuno-text-editor'] = tile('#ffffff', '#e4e4e9',
    ''.join(f'<rect x="220" y="{y}" width="{w}" height="18" rx="9" fill="#b9c4d6"/>'
            for y, w in ((300, 470), (370, 520), (440, 430), (510, 500), (580, 360), (650, 300)))
    + '<rect x="190" y="250" width="6" height="540" fill="#ff8a7a"/>'
    '<g transform="rotate(-40 640 600)">'
    '<rect x="560" y="330" width="96" height="380" rx="14" fill="#FFC23D"/>'
    '<rect x="560" y="330" width="32" height="380" fill="#FFD670"/>'
    '<rect x="560" y="300" width="96" height="52" rx="14" fill="#FF7FA0"/>'
    '<rect x="560" y="342" width="96" height="22" fill="#c7c7cf"/>'
    '<path d="M560 708 L608 800 L656 708 Z" fill="#f3d2a2"/>'
    '<path d="M592 770 L608 800 L624 770 Z" fill="#333"/>'
    '</g>')

def key(x, y, color, sym):
    marks = {
        '+': '<rect x="-60" y="-14" width="120" height="28" rx="14" fill="#fff"/><rect x="-14" y="-60" width="28" height="120" rx="14" fill="#fff"/>',
        '-': '<rect x="-60" y="-14" width="120" height="28" rx="14" fill="#fff"/>',
        'x': '<g transform="rotate(45)"><rect x="-58" y="-14" width="116" height="28" rx="14" fill="#fff"/><rect x="-14" y="-58" width="28" height="116" rx="14" fill="#fff"/></g>',
        '=': '<rect x="-60" y="-36" width="120" height="26" rx="13" fill="#fff"/><rect x="-60" y="10" width="120" height="26" rx="13" fill="#fff"/>',
    }
    return (f'<rect x="{x}" y="{y}" width="250" height="210" rx="56" fill="{color}"/>'
            f'<g transform="translate({x + 125} {y + 105})">{marks[sym]}</g>')

ICONS['zuno-calculator'] = tile('#fbfbfd', '#e1e1e8',
    '<rect x="230" y="200" width="564" height="140" rx="40" fill="#2b2d3a"/>'
    '<rect x="560" y="250" width="190" height="40" rx="20" fill="#9fa6ff"/>'
    + key(230, 380, '#FF8A1F', '+') + key(544, 380, '#3D6BFF', '-')
    + key(230, 620, '#1FB5A8', 'x') + key(544, 620, '#8A4DFF', '='))

ICONS['zuno-image-viewer'] = tile('#7FB8FF', '#FFC79A',
    '<circle cx="660" cy="350" r="86" fill="#FFF1A8"/>'
    f'<path d="{ground([(0, 760), (360, 470), (520, 640), (640, 520), (0, 790)])}" fill="#6A6ED6"/>'
    f'<path d="{ground([(0, 840), (300, 650), (470, 780), (640, 640), (0, 850)])}" fill="#3E3F9E"/>')

ICONS['zuno-document-viewer'] = tile('#FF7A62', '#D8343C',
    '<path d="M300 200 H600 L740 340 V800 Q740 830 710 830 H300 Q270 830 270 800 V230 Q270 200 300 200 Z" fill="#fff"/>'
    '<path d="M600 200 V310 Q600 340 630 340 H740 Z" fill="#ffd6d0"/>'
    + ''.join(f'<rect x="330" y="{y}" width="{w}" height="22" rx="11" fill="#f0a8a2"/>'
              for y, w in ((410, 340), (470, 300), (530, 340), (590, 260), (650, 320), (710, 220))))

ICONS['zuno-media-player'] = tile('#FF5C93', '#7A3BFF',
    '<circle cx="512" cy="512" r="250" fill="#fff" opacity=".18"/>'
    '<path d="M440 360 Q440 330 466 345 L690 490 Q714 506 690 522 L466 667 Q440 683 440 652 Z" fill="#fff"/>')

ICONS['zuno-archive'] = tile('#EDC283', '#B07E3C',
    '<rect x="100" y="430" width="824" height="16" fill="#8a5d22" opacity=".35"/>'
    '<rect x="482" y="100" width="60" height="560" fill="#5b4a3a"/>'
    + ''.join(f'<rect x="{462 if k % 2 else 512}" y="{120 + k * 34}" width="50" height="20" rx="6" fill="#d7d7dd"/>'
              for k in range(15))
    + '<rect x="462" y="640" width="100" height="150" rx="26" fill="#e9e9ef"/>'
    '<rect x="490" y="690" width="44" height="70" rx="18" fill="#b07e3c"/>')

ICONS['zuno-system-monitor'] = tile('#25323a', '#0b1013',
    ''.join(f'<rect x="170" y="{y}" width="684" height="4" fill="#ffffff" opacity=".08"/>' for y in (300, 420, 540, 660, 780))
    + '<polyline points="170,600 300,600 360,420 430,720 500,330 570,640 630,540 700,560 760,470 854,470" fill="none" '
      'stroke="#4BE38E" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>')

ICONS['zuno-settings'] = tile('#e3e3e8', '#9d9da6',
    f'<path d="{gear(512, 512, 330, 268, 14)}" fill="#5f5f68"/>'
    '<circle cx="512" cy="512" r="210" fill="#8a8a93"/>'
    f'<path d="{gear(512, 512, 175, 140, 9, .5)}" fill="#cfcfd6"/>'
    '<circle cx="512" cy="512" r="70" fill="#6b6b74"/>')

ICONS['zuno-appcenter'] = tile('#2EA8FF', '#3440FF',
    '<rect x="250" y="250" width="230" height="230" rx="62" fill="#fff"/>'
    '<rect x="544" y="250" width="230" height="230" rx="62" fill="#fff" opacity=".85"/>'
    '<rect x="250" y="544" width="230" height="230" rx="62" fill="#fff" opacity=".85"/>'
    '<circle cx="659" cy="659" r="115" fill="#fff"/>'
    '<rect x="609" y="645" width="100" height="28" rx="14" fill="#3440FF"/>'
    '<rect x="645" y="609" width="28" height="100" rx="14" fill="#3440FF"/>')

ICONS['zuno-launchpad'] = tile('#474c6b', '#20223a',
    ''.join(f'<rect x="{240 + c * 196}" y="{240 + r * 196}" width="152" height="152" rx="40" fill="{col}"/>'
            for r, row in enumerate((('#A400FF', '#3440FF', '#00C8E0'),
                                      ('#FBB000', '#FF6530', '#7032FF'),
                                      ('#008CFF', '#E100C8', '#FF8D17')))
            for c, col in enumerate(row)))

ICONS['zuno-installer'] = tile('#5b6bff', '#2a2fb8',
    '<rect x="230" y="560" width="564" height="210" rx="44" fill="#eef0ff"/>'
    '<rect x="230" y="560" width="564" height="70" rx="44" fill="#ffffff"/>'
    '<circle cx="700" cy="690" r="22" fill="#4bd38a"/>'
    '<rect x="470" y="210" width="84" height="250" rx="22" fill="#fff"/>'
    '<path d="M372 400 L512 540 L652 400 Z" fill="#fff" stroke="#fff" stroke-width="24" stroke-linejoin="round"/>')

# A Windows program: a plain program window (no one's logo).
ICONS['zuno-windows-app'] = tile('#7c8ba1', '#45536a',
    '<rect x="220" y="260" width="584" height="500" rx="46" fill="#f4f6fa"/>'
    '<path d="M220 360 V306 Q220 260 266 260 H758 Q804 260 804 306 V360 Z" fill="#d7dde8"/>'
    '<circle cx="282" cy="310" r="18" fill="#ff5f57"/><circle cx="336" cy="310" r="18" fill="#febc2e"/>'
    '<circle cx="390" cy="310" r="18" fill="#28c840"/>'
    '<rect x="280" y="420" width="200" height="140" rx="18" fill="#9fb2cc"/>'
    '<rect x="520" y="420" width="224" height="26" rx="13" fill="#c3cddb"/>'
    '<rect x="520" y="476" width="180" height="26" rx="13" fill="#c3cddb"/>'
    '<rect x="280" y="600" width="464" height="26" rx="13" fill="#c3cddb"/>'
    '<rect x="280" y="656" width="360" height="26" rx="13" fill="#c3cddb"/>')

# An Android app: a plain phone shape (no one's logo).
ICONS['zuno-android-app'] = tile('#3ddc84', '#1f9d5a',
    '<rect x="332" y="196" width="360" height="632" rx="64" fill="#f4fbf6"/>'
    '<rect x="364" y="268" width="296" height="476" rx="14" fill="#c9eed6"/>'
    '<rect x="472" y="224" width="80" height="16" rx="8" fill="#9fd9b5"/>'
    '<circle cx="512" cy="786" r="22" fill="#9fd9b5"/>'
    '<rect x="400" y="310" width="96" height="96" rx="24" fill="#3ddc84"/>'
    '<rect x="528" y="310" width="96" height="96" rx="24" fill="#7ac8ff"/>'
    '<rect x="400" y="438" width="96" height="96" rx="24" fill="#ffb74d"/>'
    '<rect x="528" y="438" width="96" height="96" rx="24" fill="#f48fb1"/>')

ICONS['zuno-help'] = tile('#3BD4A0', '#119C8A',
    '<path d="M400 410 Q400 270 512 270 Q630 270 630 390 Q630 460 560 500 Q512 528 512 590 V610" fill="none" '
    'stroke="#fff" stroke-width="72" stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="512" cy="730" r="48" fill="#fff"/>')

ICONS['zuno-welcome'] = tile('#ffffff', '#ececf2',
    '<defs>'
    '<linearGradient id="r1" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#A400FF"/><stop offset=".45" stop-color="#3440FF"/><stop offset="1" stop-color="#00DDEB"/></linearGradient>'
    '<linearGradient id="r2" x1="0" y1="1" x2="1" y2="0"><stop stop-color="#FBB000"/><stop offset=".38" stop-color="#FF6530"/><stop offset=".65" stop-color="#7032FF"/><stop offset="1" stop-color="#008CFF"/></linearGradient>'
    '<linearGradient id="r3" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#FF8D17"/><stop offset=".45" stop-color="#E100C8"/><stop offset="1" stop-color="#B600F5"/></linearGradient>'
    '</defs><g transform="translate(212 270) scale(1.12)">'
    '<path fill="url(#r1)" d="M5 105 L66 19 Q80 0 108 0 H466 Q503 0 488 35 Q480 55 455 75 L405 117 H5 Z"/>'
    '<path fill="url(#r2)" d="M310 105 H418 L138 345 Q119 364 107 387 H0 Q-8 358 17 329 Z"/>'
    '<path fill="url(#r3)" d="M0 329 L138 267 H510 L463 344 Q450 368 420 368 H40 Q-8 368 0 329 Z"/>'
    '</g>')


def trash(full):
    """A glass bin seen slightly from above. Objects, unlike apps, have no tile."""
    ribs = ''.join(f'<path d="M{x0} 340 L{x1} 860" stroke="#ffffff" stroke-opacity=".55" stroke-width="10"/>'
                   for x0, x1 in ((330, 368), (400, 425), (470, 482), (554, 542), (624, 599), (694, 656)))
    papers = ('<path d="M300 300 Q330 190 430 230 Q470 160 560 210 Q650 170 700 260 Q760 260 730 320 H300 Z" fill="#f6f6f8" stroke="#c9c9d2" stroke-width="6"/>'
              '<path d="M420 250 Q470 230 500 280 M570 230 Q620 240 630 300" fill="none" stroke="#c9c9d2" stroke-width="6"/>') if full else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}"><defs>'
            + grad('glass', '#eef0f4', '#b9bdc8', 0, 300, 0, 900) +
            '</defs><ellipse cx="512" cy="900" rx="250" ry="34" fill="#000" opacity=".15"/>'
            '<path d="M260 320 L322 862 Q326 890 360 890 H664 Q698 890 702 862 L764 320 Z" fill="url(#glass)" opacity=".92"/>'
            + ribs + papers +
            '<ellipse cx="512" cy="320" rx="262" ry="46" fill="#d6d9e1" stroke="#9fa4b2" stroke-width="10"/>'
            '<ellipse cx="512" cy="322" rx="232" ry="32" fill="#8f94a3" opacity="' + ('.25' if full else '.6') + '"/>'
            '</svg>\n')


INDEX = """[Icon Theme]
Name=ZunoOS
Comment=ZunoOS app icons; everything else comes from Papirus
Inherits=Papirus,hicolor
Directories=apps/scalable,places/scalable

[apps/scalable]
Size=256
MinSize=16
MaxSize=1024
Type=Scalable
Context=Applications

[places/scalable]
Size=256
MinSize=16
MaxSize=1024
Type=Scalable
Context=Places
"""


def main():
    out = Path(sys.argv[1])
    (out / 'apps/scalable').mkdir(parents=True, exist_ok=True)
    (out / 'places/scalable').mkdir(parents=True, exist_ok=True)
    (out / 'index.theme').write_text(INDEX)
    for name, svg in ICONS.items():
        (out / 'apps/scalable' / f'{name}.svg').write_text(svg)
    (out / 'places/scalable/user-trash.svg').write_text(trash(False))
    (out / 'places/scalable/user-trash-full.svg').write_text(trash(True))
    print(f'{len(ICONS) + 2} icons in {out}')


if __name__ == '__main__':
    main()
