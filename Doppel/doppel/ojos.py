"""Ojos dibujados por código: genera arte/boy.png y arte/girl.png con las mismas cuatro capas que arte/sona.png.
Uso: python -m doppel.ojos"""
from pathlib import Path

import cv2
import numpy as np

W, H, Q = 512, 608, 3  # tamaño de cada capa y sobremuestreo
INK = (5, 2, 5)


def curve(pts, n=160):
    """Curva suave (Catmull-Rom) que pasa por todos los puntos; cada punto puede llevar su grosor."""
    p = np.array(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        t = np.linspace(0, 1, n)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out)


def ink(mask, pts):
    for x, y, r in curve(pts):
        cv2.circle(mask, (int(x * Q), int(y * Q)), max(1, int(r * Q)), 255, -1, cv2.LINE_AA)


def blank():
    return np.zeros((H * Q, W * Q), np.uint8)


def layer(mask, col):
    a = cv2.resize(mask, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    if not isinstance(col, np.ndarray):
        col = np.full((H, W, 3), col, np.float32)
    return np.dstack([col * a[:, :, None], a * 255])


def over(a, b):
    return b + a * (1 - b[:, :, 3:] / 255)


def eye(lid, lashes, low, white, iris, shine, brow, path):
    m = blank()
    for s in [lid] + lashes:
        ink(m, s)
    top = layer(m, INK)
    # blanco: con sombra del párpado
    m = blank()
    cv2.fillPoly(m, [(curve(white + white[:1])[:, :2] * Q).astype(np.int32)], 255, cv2.LINE_AA)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    c = curve(lid)
    edge = np.interp(xx[0], c[:, 0], c[:, 1])
    col = np.full((H, W, 3), 255, np.float32)
    col[yy < edge[None] + 58] = (238, 226, 226)
    wh = layer(m, col)
    m = blank()
    for s in low:
        ink(m, s)
    wh = over(wh, layer(m, INK))
    # iris en lila: el juego cambia ese tono por el color del personaje
    cx, cy, rx, ry = iris
    m = blank()
    cv2.ellipse(m, (cx * Q, cy * Q), (rx * Q, ry * Q), 0, 0, 360, 255, -1, cv2.LINE_AA)
    r = np.hypot((xx - cx) / rx, (yy - cy) / ry)
    t = np.clip((yy - (cy - ry)) / (2 * ry), 0, 1)
    v = np.interp(t, (0, .38, .62, 1), (.10, .34, .80, 1.))
    v = np.where(np.hypot((xx - cx) / (rx * .43), (yy - cy + ry * .06) / (ry * .44)) < 1, .04, v)  # pupila
    v = np.where(r > .885, .04, v)
    im = np.stack([v * 255, v * 155, v * 205], 2).astype(np.float32)
    ir = layer(m, cv2.GaussianBlur(im, (0, 0), 1.4))
    for x, y, a, b in shine:
        m = blank()
        cv2.ellipse(m, (x * Q, y * Q), (a * Q, b * Q), 8, 0, 360, 255, -1, cv2.LINE_AA)
        ir = over(ir, layer(m, 255.))
    m = blank()
    ink(m, brow)
    at = np.hstack([top, wh, ir, layer(m, INK)]).clip(0, 255).astype(np.uint8)
    path.write_bytes(cv2.imencode(".png", at, [cv2.IMWRITE_PNG_COMPRESSION, 9])[1].tobytes())


def main():
    out = Path(__file__).resolve().parent / "arte"
    eye(lid=[(50, 268, 7), (92, 224, 13), (180, 196, 18), (280, 212, 19), (350, 268, 15), (384, 318, 5)], lashes=[],
        low=[[(196, 541, 3), (262, 532, 7), (322, 492, 4)]],
        white=[(62, 262), (110, 212), (190, 192), (280, 208), (346, 270), (352, 370), (318, 470), (250, 526), (180, 538), (110, 510), (66, 420), (54, 330)],
        iris=(192, 366, 98, 160), shine=[(160, 292, 30, 44), (232, 444, 13, 19)],
        brow=[(52, 150, 15), (150, 100, 24), (270, 86, 22), (400, 150, 7)], path=out / "boy.png")
    eye(lid=[(44, 232, 6), (84, 166, 13), (170, 124, 18), (268, 146, 20), (342, 224, 19), (384, 318, 14), (432, 340, 3)],
        lashes=[[(330, 200, 12), (388, 190, 8), (428, 154, 3)], [(366, 262, 11), (418, 262, 8), (462, 236, 3)]],
        low=[[(206, 545, 3), (272, 536, 6), (336, 488, 3)], [(290, 530, 5), (306, 552, 3)]],
        white=[(54, 230), (92, 164), (170, 124), (268, 146), (340, 224), (372, 330), (346, 450), (270, 526), (184, 542), (106, 510), (62, 420), (48, 320)],
        iris=(188, 346, 118, 190), shine=[(150, 252, 40, 58), (240, 440, 17, 25), (138, 446, 9, 13)],
        brow=[(60, 96, 7), (170, 66, 11), (290, 84, 10), (404, 170, 4)], path=out / "girl.png")


if __name__ == "__main__":
    main()
