"""Prepara los personajes para Dopple: malla ligera, texturas en una sola imagen, caras y poses.

Uso, desde la carpeta de Doppel:  python -m doppel.a_dopple <carpeta de Dopple>/personajes [nombres...]
"""
import json
import math
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pygame

from . import creador, demo, gl, render, rig, solve, vtuber
from .exportar import FACES, VS, bake, bake_program, fuente, unwrap
from .solve import axis, mats, mul, unit

GRUESO = 1.5   # cubitos más grandes que en Doppel: menos de la mitad de triángulos
ANCHO = 2048
OPEN, SOFT, PEACE, POINT = [.05] * 5, [.25, .3, .35, .4, .45], [.8, .02, .02, .9, .9], [.8, .02, .9, .95, .95]
DOWN = ((.38, -1, .05), (.22, -1, .18), (-1, 0, .2), SOFT)
HIP = ((.95, -.62, -.25), (-.80, -.50, .42), (-.5, -.2, -1), SOFT)


def pose(yaw=0., lean=0., R=DOWN, L=DOWN, head=(0, 0, 0), lift=(0, 0)):
    """Lectura inventada de la cámara. Cada brazo: dirección de arriba, de abajo, palma y dedos."""
    k, arms = demo.packet(0.), dict(L=L, R=R)
    M, Mh = mats(mul(axis((0, 1, 0), yaw), axis((0, 0, 1), lean))[None])[0], mats(axis((0, 1, 0), yaw)[None])[0]
    hip, P = np.array([0, .86, 0.]), np.zeros((33, 4))
    P[:, 3], ch = 1, hip + M @ (0, .40, 0)
    P[23, :3], P[24, :3], P[11, :3], P[12, :3] = hip + Mh @ (.10, 0, 0), hip + Mh @ (-.10, 0, 0), ch + M @ (.17, 0, 0), ch + M @ (-.17, 0, 0)
    for i, x in ((0, 0), (7, .075), (8, -.075)):
        P[i, :3] = ch + M @ (x, .22, .10 if i == 0 else 0)
    for m, h, kn, an, he, to, q in ((1, 23, 25, 27, 29, 31, lift[0]), (-1, 24, 26, 28, 30, 32, lift[1])):
        up = Mh @ np.array([.10 * m, .08 + q * .30, -q * .42])
        d = min(.775, np.linalg.norm(P[h, :3] - up))
        P[kn, :3] = (P[h, :3] + up) / 2 + Mh @ unit(np.array([.12 * m, 0, 1.])) * math.sqrt(max(0, .39 ** 2 - (d / 2) ** 2))
        P[an, :3], P[he, :3], P[to, :3] = up, up + Mh @ np.array([0, -.05, -.04]), up + Mh @ np.array([.03 * m, -.065 - q * .12, .14])
    for s, m, sh, el, wr in (("L", 1, 11, 13, 15), ("R", -1, 12, 14, 16)):
        u, f, palm = (np.array(x, float) * (m, 1, 1) for x in arms[s][:3])
        P[el, :3] = P[sh, :3] + M @ unit(u) * .27
        P[wr, :3] = P[el, :3] + M @ unit(f) * .25
        k.hands[s] = demo._hand(s, M @ unit(f), M @ palm, arms[s][3])
    k.pose = P.astype(np.float32)
    k.pose[:, :3] -= hip
    k.pose_img = np.stack([.5 + P[:, 0] * .42 / k.aspect, .93 - P[:, 1] * .42], 1).astype(np.float32)
    y, p, z = head
    k.face_R = mats(mul(axis((0, 1, 0), yaw + y), mul(axis((1, 0, 0), p), axis((0, 0, 1), z)))[None])[0]
    return k


HEART = ((.30, -.85, .50), (-.62, .45, .55), (-1, .1, -.1), SOFT)
UP = ((.75, .65, .15), (.35, 1, .1), (0, 0, 1), OPEN)
WALK = ((.55, -.85, .10), (.45, -.75, .35), (0, -1, .2), OPEN)
POSES = {
    "Parada": lambda: pose(),
    "Saludo": lambda: pose(.10, .06, R=((.75, .35, .25), (.25, 1, .15), (0, 0, 1), OPEN), head=(0, 0, .12)),
    "Paz": lambda: pose(-.12, -.05, L=((.95, -.35, .30), (-.02, 1, .12), (-.15, 0, 1), PEACE), head=(.10, 0, -.14)),
    "Manos juntas": lambda: pose(R=HEART, L=HEART, head=(.12, .14, .10)),
    "Salto": lambda: pose(.15, -.07, R=UP, L=UP, head=(0, -.06, -.08), lift=(0, .55)),
    "Paseo": lambda: pose(.75, R=WALK, L=WALK, head=(-.35, 0, .06)),
    "En jarras": lambda: pose(-.10, .03, R=HIP, L=HIP, head=(.08, -.04, .05)),
    "Señalar": lambda: pose(.15, 0, R=((.55, .10, .85), (.18, .22, 1), (0, -1, .1), POINT), L=HIP, head=(-.10, 0, .05)),
    "iPhone": lambda: pose(.12, .03, L=HIP, head=(-.06, .10, .06)),
}


class Atlas:
    """Junta imágenes en una sola, por estantes."""

    def __init__(self):
        self.x = self.y = self.row = 0
        self.items, self.gaps = [], []

    def add(self, im):
        h, w = im.shape[:2]
        for i, (x, y, gw, gh) in enumerate(self.gaps):   # primero, los huecos que dejaron los estantes anteriores
            if w <= gw and h <= gh:
                self.gaps[i:i + 1] = [(x + w, y, gw - w, h), (x, y + h, gw, gh - h)]
                self.items.append(((x, y), im))
                return x, y
        if self.x + w > ANCHO:
            self.gaps.append((self.x, self.y, ANCHO - self.x, self.row))
            self.x, self.y, self.row = 0, self.y + self.row, 0
        at = self.x, self.y
        self.items.append((at, im))
        self.x, self.row = self.x + w, max(self.row, h)
        return at

    def image(self):
        H = self.y + self.row
        out = np.full((H, ANCHO, 4), 255, np.uint8)
        for (x, y), im in self.items:
            out[y:y + im.shape[0], x:x + im.shape[1], :im.shape[2]] = im
        return out


def png(im):
    return np.frombuffer(cv2.imencode(".png", im, [cv2.IMWRITE_PNG_COMPRESSION, 9])[1].tobytes(), np.uint8)


def phone(atlas):
    """El iPhone como pieza suelta: posiciones, normales y sitio en la textura (en píxeles)."""
    v = vtuber.iphone()
    m = vtuber.Movil.__new__(vtuber.Movil)
    m.tex, m.min = type("T", (), dict(upload=lambda s, raw: setattr(s, "raw", raw), mipmap=lambda s: s))(), None
    time_, vtuber.time.localtime = vtuber.time.localtime, lambda *_: vtuber.time.struct_time((2026, 9, 18, 9, 41, 0, 4, 261, 0))
    try:
        m.screen()
    finally:
        vtuber.time.localtime = time_
    im = cv2.resize(cv2.cvtColor(np.frombuffer(m.tex.raw, np.uint8).reshape(1104, 512, 4), cv2.COLOR_RGBA2BGR), (256, 552), interpolation=cv2.INTER_AREA)
    sx, sy = atlas.add(im)
    cols, inv = np.unique(v[:, 6:9], axis=0, return_inverse=True)
    sw = np.repeat(np.repeat((cols[:, ::-1] * 255).astype(np.uint8)[None], 8, 0), 8, 1)
    cx, cy = atlas.add(sw)
    uv = np.stack([cx + inv.ravel() * 8 + 4., np.full(len(v), cy + 4.)], 1)
    lit = v[:, 9] >= 0
    uv[lit] = np.array([sx + 1, sy + 1]) + v[lit, 9:11] * (254, 550)
    return v[:, :3], v[:, 3:6], uv


def bones(a):
    """El esqueleto, para que Dopple pueda animar: nombres, padres, sitio en reposo y muelles del pelo."""
    return dict(huesos=np.array(a["names"]), padres=np.array(a["parent"], np.int16), reposo=a["bind"].astype(np.float32),
                muelles=np.array([(i, k, w, *t) for i, t, k, w in a["spring"]], np.float32).reshape(-1, 6))


def pintable(a, p, data, uv, ix):
    """Lo que necesita Dopple para pintar cualquier cara a este personaje: su malla, sus colores y el dibujo de los ojos."""
    m, f = p["mat"], a["face"]
    e = render.eye_type(f)
    lista = lambda x: [float(v) for v in np.ravel(x)]
    d = dict(uCol=lista(m["color"]), uCol2=lista(m["color2"]), uGrad=lista(m["grad"]), uIris=lista(f["iris"]), uIris2=lista(f["iris2"]), uBrow=lista(f["brow"]), uEP=lista(f["eye"]), uES=lista(f["size"]),
             uEk=lista(f.get("ek", (1., 1.))), uTr=lista(f.get("tr", (0., 0., 0., 1.))), uAcc=lista(rig.pal(a["accent"])), uDeco=int(m["deco"]), uFace=int(m["face"]), uEyeT=int(e))
    fuera = dict(pinta=np.array(json.dumps(d)), pinta_v=np.concatenate([data[:, :6], uv], 1).astype(np.float32), pinta_i=ix.astype(np.uint32))
    if e >= 0:
        k = a.get("arte") or render.EYES[e]
        fuera["pinta_ojos"] = np.fromfile(Path(render.__file__).with_name("arte") / f"{k}.png" if k in render.EYES else k, np.uint8)
    return fuera


def character(i, prog, out):
    a = creador.fija(rig.build(i))
    atlas, pos, nor, uvs, bone, wei, idx, off = Atlas(), [], [], [], [], [], [], 0
    parts = sorted((p for p in a["parts"] if p["mat"].get("only") != "adulta"), key=lambda p: (bool(p["mat"].get("alpha")), p["name"] != "face"))
    faces, solid, alpha, pinta, pieza = {}, 0, 1., {}, []
    for p in parts:   # la cara va la primera: ocupa siempre la esquina de la textura
        m = p["mat"]
        data, uv, ix = unwrap(p)
        big = m["face"] or m["deco"] in (18, 19, 20, 21, 25, 26, 27, 28, 29, 31, 32) or p["name"] == "hair"
        w, h = (2048, 1024) if p["name"] == "face" else (1024, 512) if big else (512, 256)
        im = cv2.resize(bake(prog, a, p, data, uv, ix, FACES["normal"], (w * 2, h * 2) if w < 2048 else (w, h)), (w, h), interpolation=cv2.INTER_AREA)
        at = atlas.add(im)
        if p["name"] == "face":
            pinta = pintable(a, p, data, uv, ix)
            faces = {n: bake(prog, a, p, data, uv, ix, v, (w, h)) for n, v in FACES.items()}
        P, W = data[:, :3], data[:, 10:14]
        t = ix
        e1, e2 = P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]]
        if (np.cross(e1, e2) * data[t[:, 0], 3:6]).sum() < 0:
            t = t[:, ::-1]
        pos.append(P), nor.append(data[:, 3:6]), uvs.append(np.array(at) + uv * (w, h)), bone.append(data[:, 6:10].round().astype(np.uint8)), wei.append(W / W.sum(1, keepdims=True))
        idx.append(t + off)
        pieza.append(np.full(len(P), len(pieza), np.uint8))
        off += len(P)
        if m.get("alpha"):
            alpha = float(m["alpha"])
        else:
            solid += len(t)
    tel = phone(atlas)
    im = atlas.image()
    pals, hold = [], None
    for name, make in POSES.items():
        s, b, k, t = solve.Solver(), solve.Body(a), make(), 0.
        s.mirror, v = False, vtuber.Vtuber()
        v.forced = name == "iPhone"
        if v.forced:   # el brazo derecho lo lleva el teléfono, no la cámara
            k.pose[[14, 16], 3] = 0
            k.hands.pop("R")
        for _ in range(170):
            t += 1 / 60
            k.t_pose = k.t_face = t
            k.t_hand = dict(L=t, R=t if not v.forced else -9.)
            q = s(k, t, 1 / 60)
            v.step(1 / 60, t, k, q, b, s)
            b.step(q, s.root * 0, s.lift, 1 / 60)
        pals.append(b.palette().reshape(-1, 3, 4))
        if v.forced:
            hold = v.place(b)[:3].astype(np.float32)
    H, W = im.shape[:2]
    f = out / f"{a['name']}.npz"
    np.savez_compressed(f, pos=np.concatenate(pos).astype(np.float32), nor=(np.concatenate(nor) * 127).round().astype(np.int8), uv=(np.concatenate(uvs) / (W, H)).astype(np.float32),
                        hueso=np.concatenate(bone), peso=(np.concatenate(wei) * 255).round().astype(np.uint8), tri=np.concatenate(idx).astype(np.uint32), opacos=solid, alfa=alpha, pieza=np.concatenate(pieza), piezas=np.array([p["name"] for p in parts]),   # qué prenda es cada punto: la tela de Dopple lo necesita
                        poses=np.array(list(POSES)), paletas=np.array(pals, np.float32), tel_pos=tel[0], tel_nor=tel[1], tel_uv=(tel[2] / (W, H)).astype(np.float32), tel_mano=hold, **bones(a),
                        atlas=png(im), **pinta, **{"cara_" + n: png(x) for n, x in faces.items()})
    print(f"{a['name']}: {sum(map(len, idx)):,} triángulos, textura {W}x{H}, {f.stat().st_size / 1e6:.1f} MB", flush=True)


def main():
    out, names = Path(sys.argv[1]), {n.lower() for n in sys.argv[2:]}
    creador.carga()
    pygame.display.init()
    pygame.font.init()
    for k, v in ((pygame.GL_CONTEXT_MAJOR_VERSION, 3), (pygame.GL_CONTEXT_MINOR_VERSION, 3), (pygame.GL_CONTEXT_PROFILE_MASK, 1)):
        pygame.display.gl_set_attribute(k, v)
    pygame.display.set_mode((64, 64), pygame.OPENGL | pygame.HIDDEN)
    gl.load()
    gl.glBindVertexArray(gl.gen("VertexArrays"))
    fine = rig.mesh
    rig.mesh = lambda prims, lo, hi, vox, spread: fine(prims, lo, hi, vox * GRUESO if vox > .0031 else vox, spread)   # lo fino se queda fino: una lámina delgada se cerraría
    with tempfile.TemporaryDirectory() as tmp:
        rig.CACHE = Path(tmp)   # no toca las mallas finas de Doppel
        prog = bake_program()
        out.mkdir(parents=True, exist_ok=True)
        (out / "cara.glsl").write_text(VS + "//--- color\n" + fuente(), encoding="utf-8")
        for i, n in enumerate(rig.NAMES):
            if n.lower() in names or not names and i < rig.FIJOS:
                character(i, prog, out)


if __name__ == "__main__":
    main()
