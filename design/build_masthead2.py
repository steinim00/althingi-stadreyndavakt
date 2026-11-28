"""Dagblaðshaus í Old English/NYT-stíl. ð og þ eru smíðuð úr Old London-stöfum (d + þverstrik, p + hár leggur),
þar sem Old London er ekki með íslensku stafina. Texti verður að útlínum (SVG); letrið sjálft er ekki dreift."""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
MAIN = sys.argv[1]; OUT = sys.argv[2]; TEXT = sys.argv[3] if len(sys.argv) > 3 else "Staðreyndavakt Alþingis"
f = TTFont(MAIN); gs = f.getGlyphSet(); cm = f.getBestCmap(); upm = f["head"].unitsPerEm
S = 100 / upm
def G(c): return gs[cm[ord(c)]]
def bounds(g):
    b = BoundsPen(gs); g.draw(b); return b.bounds
paths, boxes, x = [], [], 0.0
for ch in TEXT:
    if ch == " ":
        x += G(" ").width * S; continue
    sp = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    tp = lambda dx=0, dy=0: TransformPen(sp, (S, 0, 0, -S, x + dx * S, -dy * S))
    bp = BoundsPen(gs)
    if ch == "ð":
        d = G("d"); xmin, ymin, xmax, ymax = bounds(d); adv = d.width
        d.draw(tp()); d.draw(TransformPen(bp, (S, 0, 0, -S, x, 0)))
        # þverstrik yfir legginn (ská, fínt strik með hnúðum)
        y = ymax * 0.78; x0 = xmin + (xmax - xmin) * 0.30; x1 = xmax + 30; t = 34
        sp.moveTo((x0 * S + x, -(y - 25) * S)); sp.lineTo((x1 * S + x, -(y + 55) * S)); sp.lineTo((x1 * S + x, -(y + 55 + t) * S)); sp.lineTo((x0 * S + x, -(y - 25 + t) * S)); sp.closePath()
        bb = BoundsPen(gs); bb.moveTo((x0 * S + x, -(y - 25) * S)); bb.lineTo((x1 * S + x, -(y + 55 + t) * S)); bb.closePath(); boxes.append(bb.bounds)
        w = adv * S + 30 * S
    elif ch == "þ":
        p = G("p"); l = G("l"); pb = bounds(p); lb = bounds(l); adv = p.width
        p.draw(tp()); p.draw(TransformPen(bp, (S, 0, 0, -S, x, 0)))
        dx = pb[0] - lb[0] + 8
        # hár leggur úr l, bara efri hluti (klippt með því að teikna allan l og láta neðri hlutann falla inn í p-legginn)
        l.draw(tp(dx, 0)); l.draw(TransformPen(bp, (S, 0, 0, -S, x + dx * S, 0)))
        w = adv * S
    else:
        g = G(ch); g.draw(tp()); g.draw(TransformPen(bp, (S, 0, 0, -S, x, 0))); w = g.width * S
    if bp.bounds: boxes.append(bp.bounds)
    paths.append(sp.getCommands()); x += w
allp = " ".join(paths)
x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes); x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
vb = f"{x0-2:.0f} {y0-2:.0f} {x1-x0+4:.0f} {y1-y0+4:.0f}"
open(OUT, "w", encoding="utf-8").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="{TEXT}"><path fill="currentColor" d="{allp}"/></svg>')
print(vb)
