"""Desenează iconițele aplicației (fără biblioteci externe) și le salvează ca .ico + .png."""
import math
import struct
import sys
import zlib
from pathlib import Path


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


# ---------- forme (distanță cu semn) ----------
def rrect(x, y, cx, cy, hw, hh, r):
    qx, qy = abs(x - cx) - hw + r, abs(y - cy) - hh + r
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r


def circle(x, y, cx, cy, r):
    return math.hypot(x - cx, y - cy) - r


def poly(x, y, pts):
    d = float("inf")
    s = 1
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[i - 1]
        ex, ey = bx - ax, by - ay
        wx, wy = x - ax, y - ay
        t = max(0, min(1, (wx * ex + wy * ey) / (ex * ex + ey * ey)))
        d = min(d, math.hypot(wx - ex * t, wy - ey * t))
        c1, c2, c3 = y >= ay, y < by, ex * wy > ey * wx
        if (c1 and c2 and c3) or (not c1 and not c2 and not c3):
            s = -s
    return s * d


def render(size, layers):
    """layers: listă de (funcție_sdf(x,y), funcție_culoare(x,y) -> (r,g,b), opacitate)."""
    aa = 1.0 / size
    px = bytearray()
    for j in range(size):
        px.append(0)  # filtru PNG
        y = (j + 0.5) / size
        for i in range(size):
            x = (i + 0.5) / size
            r = g = b = a = 0.0
            for sdf, col, op in layers:
                cov = max(0.0, min(1.0, 0.5 - sdf(x, y) / aa)) * op
                if cov <= 0:
                    continue
                cr, cg, cb = col(x, y)
                na = cov + a * (1 - cov)
                r = (cr * cov + r * a * (1 - cov)) / na
                g = (cg * cov + g * a * (1 - cov)) / na
                b = (cb * cov + b * a * (1 - cov)) / na
                a = na
            px += bytes((round(r * 255), round(g * 255), round(b * 255), round(a * 255)))
    return png(size, bytes(px))


def png(size, raw):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def ico(pngs):
    head = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, data = b"", b""
    for size, blob in pngs:
        s = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", s, s, 0, 0, 1, 32, len(blob), offset + len(data))
        data += blob
    return head + entries + data


def gradient(top, bottom):
    t, b = hexrgb(top), hexrgb(bottom)
    return lambda x, y: tuple(t[k] + (b[k] - t[k]) * min(1, max(0, (x + y) / 2)) for k in range(3))


def solid(h):
    c = hexrgb(h)
    return lambda x, y: c


def tile():
    return lambda x, y: rrect(x, y, .5, .5, .44, .44, .2)


def app_icon():
    """Aplicația: un CD alb, cu o săgeată de descărcare."""
    bg = gradient("#6d6af8", "#4338ca")
    return [
        (tile(), bg, 1),
        (lambda x, y: circle(x, y, .47, .49, .30) - 0.012, solid("#1e1b4b"), .18),  # umbră fină
        (lambda x, y: circle(x, y, .47, .47, .30), solid("#ffffff"), 1),
        (lambda x, y: abs(circle(x, y, .47, .47, .20)) - .012, solid("#c7d2fe"), 1),
        (lambda x, y: circle(x, y, .47, .47, .095), solid("#e0e7ff"), 1),
        (lambda x, y: circle(x, y, .47, .47, .055), bg, 1),
        (lambda x, y: circle(x, y, .72, .72, .185), solid("#ffffff"), 1),
        (lambda x, y: circle(x, y, .72, .72, .155), gradient("#34d399", "#059669"), 1),
        (lambda x, y: rrect(x, y, .72, .675, .026, .06, .02), solid("#ffffff"), 1),
        (lambda x, y: poly(x, y, [(.645, .70), (.795, .70), (.72, .785)]) - .01, solid("#ffffff"), 1),
    ]


def player_icon():
    """Player-ul: buton mare de Play, cu o notă muzicală."""
    bg = gradient("#fdba74", "#ea580c")
    return [
        (tile(), bg, 1),
        (lambda x, y: circle(x, y, .5, .52, .29) - .01, solid("#7c2d12"), .18),
        (lambda x, y: circle(x, y, .5, .5, .29), solid("#ffffff"), 1),
        (lambda x, y: poly(x, y, [(.445, .385), (.445, .615), (.635, .50)]) - .025, gradient("#fdba74", "#ea580c"), 1),
    ]


def build(layers_fn, name, out):
    sizes = [256, 64, 48, 32, 24, 16]
    pngs = [(s, render(s, layers_fn())) for s in sizes]
    (out / f"{name}.ico").write_bytes(ico(pngs))
    (out / f"{name}.png").write_bytes(pngs[0][1])


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "icons")
    out.mkdir(parents=True, exist_ok=True)
    build(app_icon, "app", out)
    build(player_icon, "player", out)
    print("ok")
