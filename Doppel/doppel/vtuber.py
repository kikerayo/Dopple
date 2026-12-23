"""Modo VTuber: tu cuarto de fondo y un iPhone 18 Pro Max que sale del bolsillo al ver tu teléfono."""
import ctypes
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pygame

from . import gl, render
from .gl import Mesh, Program, Texture
from .rig import FINGERS
from .solve import OTHER, SIDE, axis, from_mat, mix, mul, reach, unit

FONDOS = Path(__file__).resolve().parent.parent / "fondos"
IMAGES = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
ROOM = 9  # número de la escena "Mi cuarto"

VS = """layout(location=0) in vec3 aP; layout(location=1) in vec3 aN; layout(location=2) in vec3 aC; layout(location=3) in vec2 aT;
uniform mat4 uVP,uM; uniform float uFat; out vec3 vN,vC,vW; out vec2 vT;
void main(){ vec4 w=uM*vec4(aP+aN*uFat,1); vW=w.xyz; vN=mat3(uM)*aN; vC=aC; vT=aT; gl_Position=uVP*w; }"""
FS = """in vec3 vN,vC,vW; in vec2 vT; out vec4 o; uniform vec3 uSun,uSunC,uSky,uEye; uniform sampler2D uT; uniform float uFat;
void main(){ if(uFat>0.){ o=vec4(.020,.010,.022,1); return; } if(vT.x>=0.){ o=vec4(texture(uT,vT).rgb*.92,1); return; }
 vec3 n=normalize(vN), v=normalize(uEye-vW); float l=smoothstep(.10,.18,dot(n,uSun)), s=smoothstep(.90,.95,dot(n,normalize(v+uSun)));
 float r=pow(1.-max(dot(n,v),0.),3.); o=vec4(vC*(uSky*.45+uSunC*(.38+.34*l))+vec3(1.)*(s*.30+r*.16),1); }"""


def smooth(a, b, x):
    t = min(1., max(0., (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ iPhone 18 Pro Max, en metros reales
W, H, Z = .0780, .1634, .00875
BURDEOS, CANTO, PLACA = (.40, .07, .14), (.50, .11, .19), (.44, .085, .16)


def slab(w, h, r, z0, z1, bevel, color, at=(0, 0), n=9, lit=False, soft=4):
    """Caja de esquinas redondas y canto biselado. lit: la tapa de arriba lleva la imagen de la pantalla."""
    a = np.concatenate([np.linspace(k, k + 1, n) for k in range(4)]) * np.pi / 2
    cx, cy = np.repeat([1, -1, -1, 1], n), np.repeat([1, 1, -1, -1], n)
    d = np.stack([np.cos(a), np.sin(a)], 1)
    m = len(a)

    def ring(inset, z, nz):
        q = np.stack([cx * (w / 2 - r), cy * (h / 2 - r)], 1) + d * (r - inset)
        return np.column_stack([q, np.full(m, z)]), np.column_stack([d * math.sqrt(1 - nz * nz), np.full(m, nz)])
    rings = []
    for t in np.linspace(math.pi / 2, 0, soft):
        rings.append(ring(bevel * (1 - math.cos(t)), z0 + bevel * (1 - math.sin(t)), -math.sin(t)))
    for t in np.linspace(0, math.pi / 2, soft):
        rings.append(ring(bevel * (1 - math.cos(t)), z1 - bevel * (1 - math.sin(t)), math.sin(t)))
    P, N, T = [], [], []
    for (p0, n0), (p1, n1) in zip(rings, rings[1:]):
        for i in range(m):
            j = (i + 1) % m
            P += [p0[i], p0[j], p1[j], p0[i], p1[j], p1[i]]
            N += [n0[i], n0[j], n1[j], n0[i], n1[j], n1[i]]
    T += [(-1, -1)] * len(P)
    for (p, _), s in ((rings[0], -1), (rings[-1], 1)):
        c = np.array([0, 0, p[0, 2]])
        for i in range(m):
            tri = [c, p[i], p[(i + 1) % m]][::s]
            P += tri
            N += [(0, 0, s)] * 3
            T += [(q[0] / w + .5, .5 - q[1] / h) if lit and s > 0 else (-1, -1) for q in tri]
    P = np.array(P) + (*at, 0)
    return np.column_stack([P, N, np.tile(color, (len(P), 1)), T]).astype(np.float32)


def iphone():
    f, b = Z / 2, -Z / 2
    out = [slab(W, H, .0125, b, f, .0022, CANTO), slab(W - .0030, H - .0030, .0112, f - .001, f + .00012, .0001, (.015, .015, .02)),
           slab(W - .0058, H - .0058, .0100, f, f + .00026, .0001, (0, 0, 0), lit=True),
           slab(W - .0070, .1120, .0085, b - .00016, b + .001, .0001, BURDEOS, (0, -.0195)),   # cristal de la espalda
           slab(W - .0050, .0400, .0120, b - .00279, b + .001, .0016, PLACA, (0, H / 2 - .0225))]  # meseta de cámaras
    y0, zb = H / 2 - .0225, b - .00279
    for x, y in ((.0245, .0092), (.0245, -.0092), (.0085, 0)):   # vista por detrás, las lentes quedan a la izquierda
        out += [slab(.0174, .0174, .0087, zb - .0022, zb + .001, .0007, (.30, .27, .29), (x, y0 + y), 7), slab(.0142, .0142, .0071, zb - .0025, zb, .0004, (.03, .03, .05), (x, y0 + y), 7),
                slab(.0068, .0068, .0034, zb - .0027, zb, .0002, (.10, .12, .24), (x, y0 + y), 6), slab(.0018, .0018, .0009, zb - .0029, zb, .0001, (.75, .80, .95), (x + .0021, y0 + y + .0023), 4)]
    out += [slab(.0062, .0062, .0031, zb - .0003, zb, .0002, (.98, .94, .82), (-.0275, y0 + .0110), 6), slab(.0052, .0052, .0026, zb - .0003, zb, .0002, (.04, .03, .05), (-.0275, y0 - .0110), 6),
            slab(.0014, .0014, .0007, zb - .0002, zb, .0001, (.04, .03, .05), (-.0275, y0), 4)]
    for x, y, h in ((1, .030, .0200), (-1, .047, .0085), (-1, .031, .0125), (-1, .015, .0125)):   # botones
        out.append(slab(.0014, h, .0006, -.0014, .0014, .0004, CANTO, (x * W / 2, y), 3))
    return np.concatenate(out)


class Movil:
    def __init__(self):
        v = iphone()
        self.mesh, self.prog = Mesh(v, [3, 3, 3, 2]), Program(VS, FS, "teléfono")
        self.tex, self.min = Texture(512, 1104), None

    def screen(self):
        """Pantalla de bloqueo con la hora de verdad."""
        t = time.localtime()
        if self.min == t.tm_min:
            return
        self.min = t.tm_min
        w, h = 512, 1104
        y, x = np.mgrid[0:h, 0:w].astype(np.float32) / h
        k = .5 + .5 * np.sin(x * 9 + np.sin(y * 7) * 1.6 + y * 5)
        im = np.stack([90 + 150 * k * y + 40 * (1 - y), 30 + 90 * k * (1 - y) + 30 * y, 150 + 90 * (1 - k * .6)], -1).clip(0, 255).astype(np.uint8)
        s = pygame.image.frombuffer(im.tobytes(), (w, h), "RGB").convert_alpha() if pygame.display.get_surface() else pygame.image.frombuffer(im.tobytes(), (w, h), "RGB")
        f = lambda z, b=False: pygame.font.Font(pygame.font.match_font("segoeuisemibold" if b else "segoeui") or None, z)
        dia = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")[t.tm_wday]
        mes = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")[t.tm_mon - 1]
        for txt, z, yy, b in ((f"{dia}, {t.tm_mday} de {mes}", 32, 118, True), (f"{t.tm_hour}:{t.tm_min:02d}", 164, 128, True)):
            i = f(z, b).render(txt, True, (255, 255, 255))
            s.blit(i, ((w - i.get_width()) // 2, yy))
        pygame.draw.rect(s, (0, 0, 0), (w // 2 - 46, 26, 92, 34), border_radius=17)   # isla, más pequeña que en el 17
        c = pygame.Surface((w - 48, 128), pygame.SRCALPHA)
        pygame.draw.rect(c, (255, 255, 255, 70), c.get_rect(), border_radius=34)
        pygame.draw.rect(c, (255, 100, 190, 255), (22, 28, 72, 72), border_radius=18)
        c.blit(f(46, True).render("D", True, (255, 255, 255)), (43, 30))
        c.blit(f(29, True).render("Dopple", True, (255, 255, 255)), (114, 22))
        c.blit(f(28).render("¡Estás en directo!", True, (255, 255, 255)), (114, 62))
        s.blit(c, (24, 780))
        pygame.draw.rect(s, (255, 255, 255), (w // 2 - 85, h - 24, 170, 7), border_radius=4)
        self.tex.upload(pygame.image.tobytes(s, "RGBA"))
        self.tex.mipmap()

    def draw(self, M, vp, eye, light):
        self.tex.bind(3)  # antes de tocar la pantalla: así no pisa el mapa de sombras
        self.screen()
        sun, sunc, sky, _ = light
        self.prog.use(uVP=vp, uM=M, uEye=eye, uSun=sun, uSunC=sunc, uSky=sky, uT=3, uFat=0.)
        gl.glDisable(0x0B44)
        self.mesh.draw()
        gl.glEnable(0x0B44)
        gl.glCullFace(0x0404)
        self.prog.set(uFat=.0013)
        self.mesh.draw()
        gl.glCullFace(0x0405)


GRIP = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)   # ejes del teléfono (columnas) vistos desde la mano


class Vtuber:
    def __init__(self):
        self.on, self.p, self.forced, self.s, self.M = False, 0., False, "R", None
        self.phone, self.file, self.blur, self.img = None, None, False, None
        self.count = 0.

    # -------------------------------------------------------- fondo
    def load(self, r, path=None):
        """Pone una foto como fondo. Devuelve False si no se puede leer."""
        if path:
            try:
                im = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
            except (OSError, cv2.error):
                im = None
            if im is None:
                return False
            k = 1920 / max(im.shape[:2])
            self.img = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else im
            self.file = Path(path)
        if self.img is None:
            return False
        im = self.img
        if self.blur:
            im = cv2.GaussianBlur(im, (0, 0), max(im.shape) / 170)
        h, w = im.shape[:2]
        if r.photo:
            gl.delete("Textures", r.photo.id)
        r.photo = Texture(w, h)
        r.photo.upload(np.ascontiguousarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGBA)).tobytes())
        # La luz del personaje sale de la foto: el color del techo para el cielo y el de abajo para el suelo.
        c = im[:, :, ::-1].astype(np.float32) / 255
        up, dn = c[:h // 2].mean((0, 1)), c[h // 2:].mean((0, 1))
        lum = float(c.mean())
        tint = c.mean((0, 1)) / max(.05, c.mean())
        render.LIGHTS[ROOM] = (render.LIGHTS[4][0], tuple((.72 + .30 * min(1, lum * 1.8)) * (1 + (tint - 1) * .35)), tuple(.36 + .42 * up), tuple(.28 + .42 * dn))
        return True

    def restore(self, r):
        """Recupera el último fondo elegido."""
        try:
            p = Path((FONDOS / "ultimo.txt").read_text(encoding="utf-8"))
        except OSError:
            return False
        return p.is_file() and self.load(r, p)

    def remember(self):
        FONDOS.mkdir(exist_ok=True)
        (FONDOS / "ultimo.txt").write_text(str(self.file), encoding="utf-8")

    def snap(self, frame, mirror):
        """Guarda lo que ve la cámara como foto de tu cuarto."""
        FONDOS.mkdir(exist_ok=True)
        p = FONDOS / time.strftime("cuarto-%Y%m%d-%H%M%S.jpg")
        p.write_bytes(cv2.imencode(".jpg", frame[:, ::-1] if mirror else frame, [1, 94])[1].tobytes())
        return p

    # -------------------------------------------------------- teléfono
    def step(self, dt, now, pk, q, body, solver):
        """Mueve la mano al bolsillo y luego a su sitio con el teléfono. Se llama antes de body.step."""
        seen = pk.phone_side if now - pk.t_phone < 1.0 else None
        want = self.forced or (self.on and seen)
        if want and self.p <= 0:
            self.s = (OTHER[seen] if solver.mirror else seen) if seen else "R"
        self.p = min(1., self.p + dt / 1.1) if want else max(0., self.p - dt / .9)
        if self.p <= 0:
            return
        s, m, S, ix, p = self.s, SIDE[self.s], body.scale, body.ix, self.p
        hand = "hand" + s
        ck, hk = body.R[ix["chest"]], body.R[ix["hips"]]
        kh = float(body.k[ix[hand]].mean())
        # bolsillo: dedos hacia abajo y palma contra la pierna
        pocket = body.pos[ix["hips"]] + hk @ (np.array([m * .165, .045, .035]) * S)
        qp = from_mat(hk @ np.array([[0, m, 0], [-m, 0, 0], [0, 0, 1.]]))
        # delante del pecho, con la pantalla hacia la cara
        head = body.at("head", (0, .10, .05))
        c = body.pos[ix["chest"]] + ck @ (np.array([m * .105, .015, .235]) * S)
        z = unit(unit(head - c) * .55 - ck[:, 2] * .75)
        y = unit(np.array([0, 1., 0]) + ck[:, 0] * -m * .16 - z * float(z @ np.array([0, 1., 0])))
        y = unit(y - z * float(y @ z))
        Rh = np.stack([np.cross(y, z), y, z], 1) @ GRIP.T
        qh = from_mat(Rh)
        hold = c - Rh @ (np.array([m * .066, -.026, .030]) * kh)
        arm, live = solver.w["body"] * solver.w["arm" + s], solver.w["h" + s]
        e = smooth(.36, 1., p)
        target, qt = pocket + (hold - pocket) * e, mix(qp, qh, e)
        take = smooth(0., .30, p)
        reach(body, q, s, target, qt, take * (1 - e * arm))
        q[hand] = mix(q[hand], qt, take * (1 - e * live))
        for f in FINGERS:   # los dedos abrazan el teléfono
            par = q[hand]
            for k in range(3):
                if f == "thumb":
                    a = [mul(axis((1, 0, 0), .95), axis((0, m, 0), .15)), axis((0, m, 0), .45), axis((0, m, 0), .35)][k]
                else:
                    a = axis((0, 0, -m), (.20, 1.15, .80)[k])
                n = f"{f}{k}{s}"
                par = mul(par, a)
                q[n] = mix(q[n], par, take)

    def place(self, body):
        """Matriz del teléfono pegado a la palma, o None si está guardado."""
        k = smooth(.30, .40, self.p)
        if k <= 0:
            return None
        i, m = body.ix["hand" + self.s], SIDE[self.s]
        kh = float(body.k[i].mean())
        M = np.eye(4)
        M[:3, :3] = body.R[i] @ GRIP * kh * k
        M[:3, 3] = body.pos[i] + body.R[i] @ (np.array([m * .066, -.026, .030]) * kh)
        return M

    def draw(self, body):
        """Función que dibuja el teléfono dentro de la escena, o None."""
        M = self.place(body)
        if M is None:
            return None
        self.phone = self.phone or Movil()
        return lambda *a: self.phone.draw(M, *a)


# ------------------------------------------------------------------ cosas de Windows
def wallpaper():
    """Ruta del fondo de escritorio de Windows, o None."""
    if sys.platform != "win32":
        return None
    b = ctypes.create_unicode_buffer(520)
    ctypes.windll.user32.SystemParametersInfoW(0x73, 520, b, 0)
    if b.value and Path(b.value).is_file():
        return Path(b.value)
    p = Path.home() / "AppData/Roaming/Microsoft/Windows/Themes/TranscodedWallpaper"
    return p if p.is_file() else None
