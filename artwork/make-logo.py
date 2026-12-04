#!/usr/bin/env python3
"""Generates UTDeck's logo files from DroidDeck's artwork (GPL-3.0): the split-D mark turned 90 degrees clockwise
into a U, its orb in Ubuntu orange, and the banner's "Deck" glyphs after a U mark and a T.

    python3 artwork/make-logo.py DROIDDECK/artwork artwork

DROIDDECK/artwork holds DroidDeck's droiddeck-banner-dark.svg. Afterwards: copy utdeck-icon.svg to
app/click/utdeck.svg, and render utdeck-social-preview.svg to utdeck-social-preview.png (1280x640), for example
with `firefox --headless --window-size=1280,640 --screenshot`."""
import re
import sys

ART, OUT = sys.argv[1], sys.argv[2]
ORANGE = "#E95420"

banner = open(f"{ART}/droiddeck-banner-dark.svg").read()
banner = re.sub(r"<metadata>.*?</metadata>", "", banner, flags=re.S)
text = re.search(r'<path fill="#FFFFFF" d="(M361\.45[^"]+)"', banner).group(1)
deck = text[text.index("M683.19 241.36"):]

# The mark's two white parts and its orb, in DroidDeck's units (x -31.98..175.93, y 0..223.72).
LEFT = "M-31.98 0H56.055V40.489A71.81 71.81 0 0 0 56.055 183.231V223.72H-31.98Z"
RIGHT = "M71.885 0.28A111.86 111.86 0 0 1 71.885 223.44V183.234A71.81 71.81 0 0 0 71.885 40.486Z"
# Turned 90 degrees clockwise and moved to the origin: 223.72 wide, 207.91 high.
W, H = 223.72, 207.91
TURN = "translate(223.72 31.98) rotate(90)"
ORB = (223.72 - 111.86, 63.98 + 31.98)          # the orb's centre once turned


def mark(fill, orb=ORANGE):
    return (f'<g transform="{TURN}"><path fill="{fill}" d="{LEFT}"/><path fill="{fill}" d="{RIGHT}"/>'
            f'<circle fill="{orb}" cx="63.98" cy="111.86" r="55.98"/></g>')


# The word: cap height 118 (y 123.36..241.36), as in DroidDeck's banner.
CAP_TOP, CAP = 123.36, 118.0
S = CAP / H                                       # the U mark is as tall as the capitals
STEM, BAR, T_W = 25.6, 22.9, 94.0                 # the font's stem and bar thickness; the T's width
GAP_UT, GAP_TD = 14.0, 10.0
DECK_X0, DECK_W = 665.47, 1040.7 - 665.47
total = W * S + GAP_UT + T_W + GAP_TD + DECK_W
X0 = (1280 - total) / 2
T_X = X0 + W * S + GAP_UT
DECK_DX = T_X + T_W + GAP_TD - DECK_X0
CX, CY = X0 + ORB[0] * S, CAP_TOP + ORB[1] * S    # rings around the orb


def t_glyph():
    x, y, s = T_X, CAP_TOP, (T_W - STEM) / 2
    return (f"M{x:.2f} {y:.2f}H{x + T_W:.2f}V{y + BAR:.2f}H{x + s + STEM:.2f}V{y + CAP:.2f}"
            f"H{x + s:.2f}V{y + BAR:.2f}H{x:.2f}Z")


def word(fill):
    return (f'<g transform="translate({X0:.3f} {CAP_TOP}) scale({S:.6f})">{mark(fill)}</g>'
            f'<path fill="{fill}" d="{t_glyph()}"/>'
            f'<path fill="{fill}" transform="translate({DECK_DX:.3f} 0)" d="{deck}"/>')


def rings(dark):
    out = []
    for r, (wo, w), (lo, l) in ((155.76, (0.091, 12), (0.26, 2.4)), (241.9, (0.052, 9.5), (0.15, 1.9)),
                                (348.1, (0.028, 7), (0.08, 1.4))):
        if dark:
            out.append(f'<circle cx="{CX:.2f}" cy="{CY:.2f}" r="{r}" fill="none" stroke="{ORANGE}" '
                       f'stroke-opacity="{wo}" stroke-width="{w}"/>')
        else:
            lo = {155.76: 0.30, 241.9: 0.17, 348.1: 0.09}[r]
        out.append(f'<circle cx="{CX:.2f}" cy="{CY:.2f}" r="{r}" fill="none" stroke="{ORANGE}" '
                   f'stroke-opacity="{lo}" stroke-width="{l}"/>')
    if dark:
        out.append(f'<circle cx="{CX:.2f}" cy="{CY:.2f}" r="123.9" fill="url(#glow)"/>')
    return "".join(out)


def card(dark, width, height, inner, rx=26):
    stops = (("#1B222B", "#0F1419", "#05070A") if dark else ("#FBF7F4", "#F2EAE4", "#E2D4CA"))
    edge = "rgba(255,255,255,0.07)" if dark else "rgba(0,0,0,0.06)"
    frame = (f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="25.5" fill="none" '
             f'stroke="{edge}"/>\n' if rx else '')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t">\n<title id="t">UTDeck</title>\n'
            f'<defs>\n<radialGradient id="bg" cx="0.36" cy="0.46" r="0.95" gradientTransform="translate(0.36 0.46) '
            f'scale(0.48 1) translate(-0.36 -0.46)">\n<stop offset="0" stop-color="{stops[0]}"/><stop offset="0.42" '
            f'stop-color="{stops[1]}"/><stop offset="1" stop-color="{stops[2]}"/></radialGradient>\n'
            f'<radialGradient id="glow"><stop offset="0.35" stop-color="{ORANGE}" stop-opacity="0.17"/>'
            f'<stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></radialGradient>\n'
            f'<clipPath id="card"><rect width="{width}" height="{height}" rx="{rx}"/></clipPath>\n</defs>\n'
            f'<g clip-path="url(#card)">\n<rect width="{width}" height="{height}" fill="url(#bg)"/>\n{inner}\n</g>\n'
            + frame + '</svg>\n')


def write(name, data):
    with open(f"{OUT}/{name}", "w") as f:
        f.write(data)


# The banners (1280x360), for the README.
write("utdeck-banner-dark.svg", card(True, 1280, 360, rings(True) + "\n" + word("#FFFFFF")))
write("utdeck-banner-light.svg", card(False, 1280, 360, rings(False) + "\n" + word("#1B1B1B")))
# The social preview (1280x640): the dark banner's content, larger and centred.
k = 1.32
write("utdeck-social-preview.svg",
      card(True, 1280, 640, f'<g transform="translate(640 320) scale({k}) translate(-640 -182.36)">'
           + rings(True) + word("#FFFFFF") + "</g>", rx=0))
# The mark alone: white with the orange orb, for dark backgrounds.
write("utdeck-mark.svg",
      f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">\n'
      f'<title id="t">UTDeck: a split U with an orange orb</title>\n{mark("#FFFFFF")}\n</svg>\n')
# The app icon (256x256): the mark on a dark rounded square, a little below the middle so it looks centred.
iw = 150.0
isc = iw / W
ix, iy = (256 - iw) / 2, (256 - H * isc) / 2 + 3
write("utdeck-icon.svg",
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">\n'
      '<defs><radialGradient id="bg" cx="0.5" cy="0.42" r="0.75"><stop offset="0" stop-color="#1B222B"/>'
      '<stop offset="1" stop-color="#05070A"/></radialGradient></defs>\n'
      '<rect width="256" height="256" rx="48" fill="url(#bg)"/>\n'
      f'<g transform="translate({ix:.3f} {iy:.3f}) scale({isc:.6f})">{mark("#FFFFFF")}</g>\n</svg>\n')
print("U mark %.1f..%.1f, T %.1f..%.1f, Deck from %.1f, orb at %.1f,%.1f" % (
    X0, X0 + W * S, T_X, T_X + T_W, DECK_X0 + DECK_DX, CX, CY))
