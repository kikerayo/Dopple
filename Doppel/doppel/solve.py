"""De puntos detectados a rotaciones de huesos (cuaterniones w,x,y,z)."""
import math

import numpy as np

from .rig import FINGERS, J, TIPS

UP, ONE = np.array([0., 1., 0.]), np.array([1., 0., 0., 0.])


def unit(v):
    return v / max(1e-9, math.sqrt(float(v @ v)))


def mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw])


def conj(q):
    return q * (1, -1, -1, -1)


def cross(a, b):
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


def turn(q, v):
    t = 2 * cross(q[1:], v)
    return v + q[0] * t + cross(q[1:], t)


def arc(a, b):
    """Giro más corto que lleva el vector unitario a hasta b."""
    d = float(a @ b)
    if d < -.9995:
        ax = unit(cross(a, UP if abs(a[1]) < .9 else np.array([1., 0, 0])))
        return np.array([0., *ax])
    q = np.array([1 + d, *cross(a, b)])
    return q / math.sqrt(float(q @ q))


def axis(v, ang):
    s = math.sin(ang / 2)
    return np.array([math.cos(ang / 2), v[0] * s, v[1] * s, v[2] * s])


def from_mat(m):
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
                  [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                  [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]]) / 3
    w, v = np.linalg.eigh(k)
    q = v[[3, 0, 1, 2], w.argmax()]
    return q if q[0] >= 0 else -q


def mats(q):
    """(n,4) -> (n,3,3)"""
    w, x, y, z = q.T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y),
                     2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                     2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)


def mix(a, b, t):
    q = a * (1 - t) + b * (t if float(a @ b) >= 0 else -t)
    return q / math.sqrt(float(q @ q))


def frame(x, y):
    """Base ortonormal con x exacto e y aproximado."""
    x = unit(x)
    z = unit(cross(x, y))
    return np.stack([x, cross(z, x), z], 1)


class OneEuro:
    """Filtro que quita temblor en reposo sin retrasar los gestos rápidos."""

    def __init__(self, low=1.6, beta=.9):
        self.low, self.beta, self.x = low, beta, None

    def __call__(self, x, t):
        if self.x is None or t - self.t > .6 or x.shape != self.x.shape:
            self.x, self.dx, self.t = x.copy(), np.zeros_like(x), t
            return x
        dt = max(1e-3, t - self.t)
        a = lambda f: 1 / (1 + 1 / (2 * math.pi * f * dt))
        self.dx += a(1.2) * ((x - self.x) / dt - self.dx)
        sp = np.linalg.norm(self.dx, axis=-1, keepdims=True) if x.ndim > 1 else np.abs(self.dx)
        self.x = self.x + a(self.low + self.beta * 6 * sp) * (x - self.x)
        self.t = t
        return self.x


SWAP = np.array([0, 4, 5, 6, 1, 2, 3, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17, 20, 19, 22, 21, 24, 23, 26, 25, 28, 27, 30, 29, 32, 31])
OTHER = {"L": "R", "R": "L"}
BIND = {n: np.array(p, float) for n, (_, p) in J.items()}
FDIR = {}
for _s in "LR":
    for _f in FINGERS:
        for _k in range(3):
            _n = f"{_f}{_k}{_s}"
            FDIR[_n] = unit(np.array(J[f"{_f}{_k + 1}{_s}"][1] if _k < 2 else TIPS[_n]) - BIND[_n])
SIDE = {"L": 1., "R": -1.}
HAND_BIND = {s: frame(np.array([SIDE[s], 0, 0]), np.array([0, 0, 1.])) for s in "LR"}
FACE_KEYS = ("blinkL", "blinkR", "lookX", "lookY", "browUp", "browDown", "open", "smile", "pucker", "wink")


class Solver:
    def __init__(self):
        self.mirror = True
        self.reset()

    def reset(self):
        self.f_pose, self.f_img = OneEuro(3.2, 1.6), OneEuro(2.5, 1.6)
        self.f_hand = {s: OneEuro(3.5, 2.5) for s in "LR"}
        self.f_face = OneEuro(2.0, 1.2)
        self.w = {k: 0. for k in ("body", "armL", "armR", "legL", "legR", "hL", "hR", "face")}
        self.scale0 = self.foot0 = None
        self.neutral_pitch, self.neutral_head = 0., ONE
        self.want_neutral = False
        self.root = np.zeros(3)
        self.lift = 0.
        self.face = np.zeros(10)
        self.curl = {"L": .25, "R": .25}
        self.last_q, self.last_t = {}, 0.
        self.raw = None

    crossed, sense = False, dict(head=dict(L=False, R=False), raised=False, gap=9., joined=False, sure=False)

    def calibrate(self):
        self.want_neutral = True

    # ------------------------------------------------ postura de reposo
    @staticmethod
    def idle(t):
        q = {"hips": axis((0, 1, 0), .05 * math.sin(t * .6))}
        q["spine"] = q["hips"]
        q["chest"] = mul(axis((1, 0, 0), .02 * math.sin(t * 1.7)), q["hips"])
        q["neck"] = q["chest"]
        q["head"] = mul(axis((0, 1, 0), .16 * math.sin(t * .43)), axis((1, 0, 0), .04 * math.sin(t * .9)))
        for s, m in SIDE.items():
            down = -m * (1.24 + .02 * math.sin(t * 1.7))
            q["arm" + s] = mul(q["chest"], axis((0, 0, 1), down))
            q["fore" + s] = mul(axis((1, 0, 0), -.22), q["arm" + s])
            q["hand" + s] = q["fore" + s]
            q["leg" + s] = axis((0, 0, 1), m * .035)
            q["shin" + s] = q["leg" + s]
            q["foot" + s] = axis((0, 1, 0), m * .16)
        return q

    @staticmethod
    def rest_fingers(q, s, curl):
        m = SIDE[s]
        for f in FINGERS:
            par = q["hand" + s]
            for k in range(3):
                a = curl * (.35 if f == "thumb" else 1.0)
                ax = np.array([0, 0, -m]) if f != "thumb" else np.array([0., m, 0])
                par = q[f"{f}{k}{s}"] = mul(par, axis(ax, a))

    # ------------------------------------------------ una lectura -> objetivo
    def __call__(self, pk, now, dt):
        q = self.idle(now)
        M = self.mirror
        ease = lambda k, on, r=7.: self.w.__setitem__(k, self.w[k] + ((1. if on else 0.) - self.w[k]) * min(1, dt * r))
        have = pk.pose is not None and now - pk.t_pose < .45
        ease("body", have)
        tracked = {}
        yaw = q["hips"]
        if pk.pose is not None and self.w["body"] > .01:
            W, img = pk.pose[:, :3].astype(float), pk.pose_img.astype(float)
            vis = pk.pose[:, 3]
            if M:
                W, img, vis = W[SWAP] * (-1, 1, 1), img[SWAP], vis[SWAP]
                img = np.stack([1 - img[:, 0], img[:, 1]], 1)
            W = self.f_pose(W, pk.t_pose)
            img = self.f_img(img, pk.t_pose)
            tracked, yaw = self._body(W, img, vis, pk.aspect, have, ease)
        else:
            self.crossed, self.sense = False, Solver.sense
            for k in ("armL", "armR", "legL", "legR"):
                ease(k, False)
            self.root *= 1 - min(1, dt * 2)
            self.lift *= 1 - min(1, dt * 6)

        for n, v in tracked.items():
            limb = n if n in self.w else ("arm" + n[-1] if n[:-1] in ("fore", "hand") else "leg" + n[-1] if n[:-1] in ("shin", "foot") else None)
            t = self.w["body"] * (self.w[limb] if limb else 1)
            q[n] = mix(q[n], v, t * t * (3 - 2 * t))

        self._face(pk, q, now, ease, dt)
        for s in "LR":
            self._hand(pk, q, s, now, ease)
        return q

    def _body(self, W, im, vis, asp, have, ease):
        out = {}
        sh, hp = (W[11] + W[12]) / 2, (W[23] + W[24]) / 2
        up = unit(sh - hp)
        hips_ok = min(vis[23], vis[24]) > .5
        xs = W[11] - W[12]
        yaw_ang = math.atan2(-xs[2], xs[0])
        if self.want_neutral and have:
            u = turn(axis((0, 1, 0), -yaw_ang), up)
            self.neutral_pitch = math.atan2(u[2], u[1])
            self.scale0 = self.foot0 = None
        # Quita la inclinación fija de una cámara que mira desde arriba o desde abajo.
        fix = axis((1, 0, 0), -self.neutral_pitch)
        Rf = mats(fix[None])[0]
        W = W @ Rf.T
        up, xs = Rf @ up, Rf @ xs
        if not hips_ok:  # en un escritorio la cadera es una suposición: enderezamos
            up = unit(up * .35 + UP * .65)
        chest = from_mat(frame(xs, up))
        # Muñecas cruzadas delante del pecho, medidas en el cuerpo real y no en el avatar.
        sx, l, r, waist = unit(xs), W[15], W[16], (W[23] + W[24]) / 2
        hi = lambda p: float((p - waist) @ up) / max(.2, float((W[11] - W[23]) @ up))
        self.crossed = bool(have and float((l - r) @ sx) < -.05 and .25 < hi(l) < 1.25 and .25 < hi(r) < 1.25
                            and min(vis[15], vis[16]) > .5)
        xh = W[23] - W[24] if hips_ok else xs
        yh = math.atan2(-xh[2], xh[0])
        yaw = axis((0, 1, 0), yh)
        lean = from_mat(frame(xh, unit(up * .6 + UP * .4)))
        out["hips"], out["chest"] = lean, chest
        out["spine"] = mix(lean, chest, .5)
        ears = W[7] - W[8]
        nose = W[0] - (W[7] + W[8]) / 2
        head = from_mat(frame(ears, unit(np.cross(nose, ears) * 1.0 + UP * .02)))
        self.pose_head = head
        out["head"], out["neck"] = head, mix(chest, head, .4)

        # Medidas en metros sobre la persona: el avatar puede tener otras proporciones.
        skull, wr = (W[7] + W[8]) / 2, {"L": l, "R": r}
        sure = bool(have and min(vis[15], vis[16]) > .5)
        gap = float(np.linalg.norm(l - r))
        above = {s: float((wr[s] - skull) @ up) for s in "LR"}
        self.sense = dict(
            head={s: bool(have and vis[15 if s == "L" else 16] > .45 and np.linalg.norm(wr[s] - skull) < .29 and above[s] > -.02) for s in "LR"},
            raised=sure and min(above.values()) > .30, gap=gap, sure=sure,
            joined=sure and not self.crossed and gap < .19 and .15 < hi(l) < 1.15)
        for s, (a, b, c) in {"L": (11, 13, 15), "R": (12, 14, 16)}.items():
            ease("arm" + s, have and vis[b] > .35 and vis[c] > .3)
            x = np.array([SIDE[s], 0, 0])
            qa = mul(arc(turn(chest, x), unit(W[b] - W[a])), chest)
            qf = mul(arc(turn(qa, x), unit(W[c] - W[b])), qa)
            out["arm" + s], out["fore" + s], out["hand" + s] = qa, qf, qf
        for s, (a, b, c, h, t) in {"L": (23, 25, 27, 29, 31), "R": (24, 26, 28, 30, 32)}.items():
            ease("leg" + s, have and vis[b] > .55 and vis[c] > .5 and hips_ok, 5.)
            qa = mul(arc(-UP, unit(W[b] - W[a])), yaw)
            qf = mul(arc(turn(qa, -UP), unit(W[c] - W[b])), qa)
            toe = W[t] - W[h]
            toe[1] = toe[1] + .12 * math.hypot(toe[0], toe[2])  # el zapato ya lleva su suela
            fwd = turn(yaw, np.array([0, 0, 1.]))
            toe = unit(toe)
            qt = mul(arc(fwd, toe), yaw) if float(toe @ fwd) > -.3 else yaw
            out["leg" + s], out["shin" + s], out["foot" + s] = qa, qf, qt

        # Escala imagen/metros con los puntos fiables: da posición y profundidad reales.
        ids = [11, 12] + ([23, 24] if hips_ok else [7, 8])
        p, w = im[ids] * (asp, 1), W[ids][:, :2]
        spread = np.linalg.norm(w - w.mean(0))
        if have and spread > .05:
            k = float(np.linalg.norm(p - p.mean(0)) / spread)
            c = (im[23] + im[24]) / 2 if hips_ok else (im[11] + im[12]) / 2
            if self.scale0 is None:
                self.scale0 = k
            x = (c[0] - .5) * asp / max(k, .05)
            z = 2.0 * (1 - self.scale0 / max(k, .05))
            goal = np.array([np.clip(x, -1.1, 1.1), 0, np.clip(z, -1.2, .8)])
            self.root += (goal - self.root) * .25
            feet = min(vis[27], vis[28]) > .6
            if feet:
                low = float(max(im[27, 1], im[28, 1]))
                if self.foot0 is None:
                    self.foot0 = low
                j = (self.foot0 - low) / k
                self.foot0 += (low - self.foot0) * (.25 if low > self.foot0 else .012)
                self.lift += ((j if j > .05 else 0.) - self.lift) * .5
            else:
                self.foot0, self.lift = None, self.lift * .8
        return out, yaw

    def _face(self, pk, q, now, ease, dt):
        ok = pk.face_R is not None and now - pk.t_face < .5
        ease("face", ok)
        b = pk.blend if ok else {}
        if pk.face_R is not None and self.w["face"] > .01:
            R = pk.face_R.astype(float)
            if self.mirror:
                R = R * np.array([[1, -1, -1], [-1, 1, 1], [-1, 1, 1]])
            h = from_mat(R)
            if self.want_neutral and ok:
                self.neutral_head = h
            h = mul(h, conj(self.neutral_head))
            q["head"] = mix(q["head"], h, self.w["face"])
            q["neck"] = mix(q["chest"], q["head"], .4)
        if ok or pk.pose is not None:
            self.want_neutral = False
        g = lambda k: float(b.get(k, 0.))
        L, Rr = ("Right", "Left") if self.mirror else ("Left", "Right")
        if ok:
            # Una mirada hacia abajo baja el párpado: se descuenta para no confundirla con parpadeo.
            look_dn = (g("eyeLookDownLeft") + g("eyeLookDownRight")) / 2
            bl = [np.clip((g("eyeBlink" + s) - .22 - .35 * look_dn) / .38, 0, 1) for s in (L, Rr)]
            lx = (g("eyeLookOutLeft") - g("eyeLookInLeft") + g("eyeLookInRight") - g("eyeLookOutRight")) / 2
            ly = (g("eyeLookUpLeft") + g("eyeLookUpRight")) / 2 - look_dn
            v = [bl[0], bl[1], np.clip(lx * (-1 if self.mirror else 1) * 1.5, -1, 1), np.clip(ly * 1.4, -1, 1),
                 np.clip(g("browInnerUp") * 1.1 + (g("browOuterUpLeft") + g("browOuterUpRight")) * .4, 0, 1),
                 np.clip((g("browDownLeft") + g("browDownRight")) * .8, 0, 1), np.clip(g("jawOpen") * 1.7 - .03, 0, 1),
                 np.clip((g("mouthSmileLeft") + g("mouthSmileRight")) * .65 - (g("mouthFrownLeft") + g("mouthFrownRight")) * .7, -1, 1),
                 np.clip(g("mouthPucker") * 1.1 - .25, 0, 1), 0]
        else:
            t = now % 3.7
            k = max(0, 1 - abs(t - .1) / .1)
            v = [k, k, .3 * math.sin(now * .43), 0, .1, 0, 0, .35, 0, 0]
        v = np.array(v, float)
        rate = np.array([30, 30, 14, 14, 12, 12, 24, 14, 14, 10.])
        self.face += (v - self.face) * np.minimum(1, dt * rate)

    def _hand(self, pk, q, s, now, ease):
        src = OTHER[s] if self.mirror else s
        H = pk.hands.get(src)
        ok = H is not None and now - pk.t_hand[src] < .35
        ease("h" + s, ok, 9.)
        self.rest_fingers(q, s, .22)
        w = self.w["h" + s]
        if H is None or w < .01:
            self.curl[s] += (.25 - self.curl[s]) * .1
            return
        H = H.astype(float)
        if self.mirror:
            H = H * (-1, 1, 1)
        H = self.f_hand[s](H * 10, pk.t_hand[src]) / 10
        F = frame(H[9] - H[0], H[5] - H[17])
        qh = from_mat(F @ HAND_BIND[s].T)
        t = {"hand" + s: qh}
        curls = []
        for i, f in enumerate(FINGERS):
            par = qh
            for k in range(3):
                a = 1 + i * 4 + k
                n = f"{f}{k}{s}"
                par = t[n] = mul(arc(turn(par, FDIR[n]), unit(H[a + 1] - H[a])), par)
            if i:
                a = 1 + i * 4
                curls.append(1 - np.linalg.norm(H[a + 3] - H[0]) / (np.linalg.norm(H[a] - H[0]) * 1.95))
        self.curl[s] = float(np.clip(np.mean(curls) * 2.0, 0, 1))
        for n, v in t.items():
            q[n] = mix(q[n], v, w)
        # Reparte la torsión de la muñeca por el antebrazo, como hacen cúbito y radio.
        rel = mul(conj(q["fore" + s]), q["hand" + s])
        tw = np.array([rel[0], rel[1], 0, 0])
        if tw @ tw > .01:
            tw = tw / math.sqrt(float(tw @ tw))
            q["fore" + s] = mul(q["fore" + s], mix(ONE, tw, .5))


class Body:
    """Suaviza a la frecuencia de pantalla, encadena huesos y simula pelo, orejas y cola."""

    def __init__(self, avatar):
        self.a = avatar
        self.names, self.ix, self.parent, self.bind = avatar["names"], avatar["ix"], avatar["parent"], avatar["bind"].astype(float)
        n = len(self.names)
        self.q = np.tile(ONE, (n, 1))
        self.pos = self.bind.copy()
        self.root = np.zeros(3)
        self.R = mats(self.q)
        self.springs = [dict(i=i, d=unit(t - self.bind[i]), L=float(np.linalg.norm(t - self.bind[i])), k=k, w=w,
                             tip=t.astype(float), v=np.zeros(3)) for i, t, k, w in avatar["spring"]]
        self.dyn = {s["i"]: s for s in self.springs}
        self.rate = np.full(n, 34.)
        for name, k in self.ix.items():
            if name.startswith(("leg", "shin", "foot", "hips")):
                self.rate[k] = 26.
        h = self.ix["head"]
        self.ear = self.wag = self.clock = 0.
        self.kind = {k: "ear" if m.startswith("ear") else "wag" if m == "tail0" else "ant" if m == "ant" else "" for m, k in self.ix.items()}
        self.big = [k for k in range(n) if self._under(k, h)]
        self.gap = np.ones((n, 3))
        self.gap[h] = avatar.get("gap", .25)
        for s in self.springs:
            s["L0"] = s["L"]
        self.shape({})

    def shape(self, form):
        """Aplica las proporciones del editor. k es la escala de cada hueso en sus tres ejes."""
        from .editor import bone_scale
        form = {**form, **{k: v * form.get(k, 1.) for k, v in self.a.get("forma", {}).items()}}  # proporciones propias del personaje
        self.scale = S = self.a.get("scale", 1.) * form.get("alto", 1.)
        self.k = bone_scale(self.names, form)
        self.k[self.big] = self.a.get("head", 1.30) * form.get("cabeza", 1.)
        self.gap[self.ix["head"]] = max(self.a.get("gap", .25), form.get("cuello", 0.))
        for s in "LR":
            self.gap[self.ix["arm" + s], 0] = form.get("hombros", 1.)
        self.k *= S
        for s in self.springs:
            s["L"] = s["L0"] * float(self.k[s["i"]].mean())
        self.sole = [np.array([[0, -.085, -.06], [0, -.085, .13]]) * S] * 2

    def _under(self, k, h):
        while k >= 0:
            if k == h:
                return True
            k = self.parent[k]
        return False

    def step(self, target, root, lift, dt):
        tq = np.array([target.get(n, ONE) for n in self.names])
        for i, n in enumerate(self.names):
            if n not in target:
                tq[i] = self.q[i]
        sg = np.where((tq * self.q).sum(1, keepdims=True) < 0, -1., 1.)
        a = (1 - np.exp(-dt * self.rate))[:, None]
        self.q += (tq * sg - self.q) * a
        self.q /= np.linalg.norm(self.q, axis=1, keepdims=True)
        self.R = R = mats(self.q)
        self.root += (root + (0, lift, 0) - self.root) * (1 - math.exp(-dt * 12))
        dt = min(dt, .033)
        pos = self.pos
        old_hip = pos[0].copy()
        pos[0] = self.bind[0] * self.scale
        self.clock += dt
        for i in range(1, len(self.names)):
            p = self.parent[i]
            if i not in self.dyn:
                pos[i] = pos[p] + R[p] @ ((self.bind[i] - self.bind[p]) * self.k[p] * self.gap[i])
        # Apoya la suela más baja en el suelo: agacharse funciona solo.
        low = min(float((pos[self.ix["foot" + s]] + (R[self.ix["foot" + s]] @ pts.T).T)[:, 1].min())
                  for s, pts in zip("LR", self.sole))
        shift = np.array([self.root[0], self.root[1] - low, self.root[2]])
        self.low = low
        pos += shift
        for s in self.springs:
            i, p = s["i"], self.parent[s["i"]]
            pos[i] = pos[p] + R[p] @ ((self.bind[i] - self.bind[p]) * self.k[p])
            sd, kind = s["d"], self.kind[i]
            if kind == "ear" and abs(self.ear) > .01:
                sd = turn(axis((0, 0, 1), -math.copysign(self.ear, sd[0])), sd)
            elif kind in ("wag", "ant") and self.wag > .01:
                sd = turn(axis((0, 1, 0) if kind == "wag" else (0, 0, 1), self.wag * math.sin(self.clock * 15)), sd)
            if s.get("g"):  # peso: el mechón cae hacia el suelo aunque se ladee la cabeza
                sd = unit(sd * (1 - s["g"]) - R[p][1] * s["g"])
            rest = pos[i] + R[p] @ sd * s["L"]
            w = s["w"]
            s["v"] += ((rest - s["tip"]) * w * w - s["v"] * 2 * s["k"] * w) * dt
            s["tip"] = s["tip"] + s["v"] * dt
            d = unit(s["tip"] - pos[i])
            base = R[p] @ sd
            c = float(d @ base)
            if c < .55:  # tope: ningún mechón se dobla hacia dentro de la cabeza
                d = unit(base * .55 + unit(d - base * c + 1e-6) * .835)
            s["tip"] = pos[i] + d * s["L"]
            self.q[i] = mul(arc(R[p] @ s["d"], d), self.q[p])
            R[i] = mats(self.q[i][None])[0]
        return pos, R

    def palette(self):
        """Tres vec4 por hueso (matriz 3x4 de piel)."""
        R = self.R * self.k[:, None, :]
        t = self.pos - np.einsum("nij,nj->ni", R, self.bind)
        return np.concatenate([R, t[:, :, None]], 2).reshape(-1, 4).astype(np.float32)

    def at(self, name, local=(0, 0, 0)):
        i = self.ix[name]
        return self.pos[i] + self.R[i] @ (np.asarray(local, float) * self.k[i])


def reach(body, q, s, target, hand_q, w):
    """Lleva una mano a un punto (IK de dos huesos) con peso w. Usa las posiciones del cuadro anterior."""
    ix, m = body.ix, SIDE[s]
    a = body.pos[ix["arm" + s]]
    L1, L2 = (float(np.linalg.norm(body.bind[ix[y + s]] - body.bind[ix[x + s]])) * body.scale for x, y in (("arm", "fore"), ("fore", "hand")))
    v = target - a
    d = min(max(float(np.linalg.norm(v)), abs(L1 - L2) + .01), (L1 + L2) * .995)
    v = unit(v)
    c = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)
    pole = body.R[ix["chest"]] @ np.array([m * 1., -.15, .25])
    pole = unit(pole - v * float(pole @ v))
    elbow = a + v * L1 * c + pole * L1 * math.sqrt(max(0, 1 - c * c))
    x = np.array([m, 0, 0])
    up = mul(arc(turn(q["chest"], x), unit(elbow - a)), q["chest"])
    fo = mul(arc(turn(up, x), unit(a + v * d - elbow)), up)
    rel = {n: mul(conj(q["hand" + s]), q[n]) for n in (f"{f}{k}{s}" for f in FINGERS for k in range(3))}
    q["arm" + s], q["fore" + s] = mix(q["arm" + s], up, w), mix(q["fore" + s], fo, w)
    q["hand" + s] = mix(q["hand" + s], hand_q, w)
    for n, r in rel.items():
        q[n] = mul(q["hand" + s], r)
