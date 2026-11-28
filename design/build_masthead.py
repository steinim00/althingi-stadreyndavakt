"""Býr til dagblaðshaus (SVG) í Old English/NYT-stíl úr Old London, með ð og þ úr UnifrakturMaguntia
(Old London er ekki með íslenska stafi). Texti breytist í útlínur; letrið sjálft er ekki dreift."""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen

MAIN, DONOR = sys.argv[1], sys.argv[2]
TEXT = sys.argv[3] if len(sys.argv) > 3 else "Staðreyndavakt Alþingis"
OUT = sys.argv[4] if len(sys.argv) > 4 else "masthead.svg"
fm, fd = TTFont(MAIN), TTFont(DONOR)
def info(f):
    gs = f.getGlyphSet(); cm = f.getBestCmap(); upm = f['head'].unitsPerEm
    bp = BoundsPen(gs); gs[cm[ord('x')]].draw(bp); xh = bp.bounds[3]
    return gs, cm, upm, xh
gm, cmm, um, xm = info(fm); gd, cmd, ud, xd = info(fd)
scale_main = 100 / um
d_scale = scale_main * (xm / um) / (xd / ud) * (um / 1) / (1)  # donor scaled so x-heights match
# x-height match: donor_scale * xd = main_scale * xm
donor_scale = scale_main * xm / xd
x = 0; paths = []; boxes = []
for ch in TEXT:
    if ch in "ðþÞÐ":
        gs, cm, sc = gd, cmd, donor_scale
        gl = gs[cm[ord(ch)]]; adv = gl.width * sc
    else:
        gs, cm, sc = gm, cmm, scale_main
        gl = gs[cm[ord(ch)]]; adv = gl.width * sc
    if ch == " ":
        x += adv; continue
    sp = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip('0').rstrip('.'))
    gl.draw(TransformPen(sp, (sc, 0, 0, -sc, x, 0)))
    bp = BoundsPen(gs); gl.draw(TransformPen(bp, (sc, 0, 0, -sc, x, 0))); boxes.append(bp.bounds)
    paths.append(sp.getCommands()); x += adv
allp = " ".join(paths)
x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes); x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
vb = f"{x0-2:.0f} {y0-2:.0f} {x1-x0+4:.0f} {y1-y0+4:.0f}"
open(OUT, "w", encoding="utf-8").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="{TEXT}"><path fill="currentColor" d="{allp}"/></svg>')
print(vb)
