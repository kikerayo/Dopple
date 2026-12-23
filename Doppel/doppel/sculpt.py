"""Escultor: funciones de distancia -> malla suave (surface nets) con pesos de huesos."""
import numpy as np


class Prim:
    def __init__(self, fn, bone, k=0.02, op="+"):
        self.fn, self.bone, self.k, self.op = fn, bone, k, op


def _v(a):
    return np.asarray(a, np.float32)


def rot(x=0, y=0, z=0):
    """Matriz de rotación en grados, orden Z·Y·X."""
    x, y, z = np.radians([x, y, z])
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return (Z @ Y @ X).astype(np.float32)


def cap(a, b, ra, rb, bone, k=0.02, op="+", flat=None):
    """Cápsula cónica. flat=(eje, factor) la aplasta en un eje."""
    a, b = _v(a), _v(b)
    ba = b - a
    L = float(ba @ ba) + 1e-9

    def fn(p):
        h = np.clip(((p - a) @ ba) / L, 0, 1)
        d = p - (a + h[:, None] * ba)
        if flat:
            d[:, flat[0]] /= flat[1]
        return (np.linalg.norm(d, axis=1) - (ra + (rb - ra) * h)) * (flat[1] if flat else 1)
    return Prim(fn, bone, k, op)


def ell(c, r, bone, k=0.02, op="+", R=None):
    c, r = _v(c), _v(r)

    def fn(p):
        q = p - c
        if R is not None:
            q = q @ R
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
    return Prim(fn, bone, k, op)


def box(c, h, r, bone, k=0.004, op="+", R=None):
    c, h = _v(c), _v(h) - r

    def fn(p):
        q = p - c
        if R is not None:
            q = q @ R
        q = np.abs(q) - h
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
    return Prim(fn, bone, k, op)


def torus(c, R0, r, bone, k=0.01, op="+", axis=1, squash=1.0):
    c = _v(c)
    o = [i for i in range(3) if i != axis]

    def fn(p):
        q = p - c
        return np.hypot(np.hypot(q[:, o[0]], q[:, o[1]] / squash) - R0, q[:, axis]) - r
    return Prim(fn, bone, k, op)


def _field(prims, p, need_all=False):
    d, each = None, []
    for pr in prims:
        e = pr.fn(p)
        if pr.op == "+":
            each.append(e)
            if d is None:
                d = e
            else:
                h = np.clip(0.5 + 0.5 * (d - e) / pr.k, 0, 1)
                d = d + (e - d) * h - pr.k * h * (1 - h)
        elif pr.op == "-":
            h = np.clip(0.5 - 0.5 * (d + e) / pr.k, 0, 1)
            d = d + (-e - d) * h + pr.k * h * (1 - h)
        else:
            h = np.clip(0.5 - 0.5 * (e - d) / pr.k, 0, 1)
            d = e + (d - e) * h + pr.k * h * (1 - h)
    return (d, each) if need_all else d


_CORN = np.array([[i & 1, i >> 1 & 1, i >> 2 & 1] for i in range(8)])
_EDGES = [(i, i | b) for i in range(8) for b in (1, 2, 4) if not i & b]


def mesh(prims, lo, hi, vox, spread=0.018):
    """Devuelve vértices, normales, huesos (n,4), pesos (n,4) y triángulos."""
    lo, hi = _v(lo), _v(hi)
    n = np.ceil((hi - lo) / vox).astype(int) + 1
    ax = [lo[i] + np.arange(n[i], dtype=np.float32) * vox for i in range(3)]
    grid = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    v = np.concatenate([_field(prims, c) for c in np.array_split(grid, len(grid) // 60000 + 1)]).reshape(n)
    s, cells, P = _cells(v, lo, vox)

    def grad(p):
        e = vox * 0.35
        return np.stack([_field(prims, p + d) - _field(prims, p - d) for d in np.eye(3, dtype=np.float32) * e], 1) / (2 * e)

    for _ in range(2):  # pega cada vértice a la superficie exacta
        g = grad(P)
        step = _field(prims, P)[:, None] * g / np.maximum((g * g).sum(1, keepdims=True), 0.2)
        P = P - np.clip(step, -vox * 0.6, vox * 0.6)
    N = grad(P)
    tri = _tris(s, cells)
    largo = np.linalg.norm(N, axis=1)
    mal = largo < .25   # justo en medio de una lámina fina no hay pendiente: la normal sale de los triángulos de alrededor
    if mal.any():
        f, g = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]), np.zeros_like(P)
        if (f * N[tri[:, 0]]).sum() < 0:
            f = -f
        for i in range(3):
            np.add.at(g, tri[:, i], f)
        N[mal] = g[mal]
        N[np.linalg.norm(N, axis=1) < 1e-12] = (0, 1, 0)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    _, each = _field(prims, P, True)
    bones = [pr.bone for pr in prims if pr.op == "+"]
    uniq = sorted(set(bones))
    D = np.stack([np.min([each[i] for i, b in enumerate(bones) if b == u], axis=0) for u in uniq], 1)
    W = np.exp(-(D - D.min(1, keepdims=True)) / spread)
    if W.shape[1] < 4:
        W = np.pad(W, ((0, 0), (0, 4 - W.shape[1])))
        uniq = uniq + [uniq[0]] * (4 - len(uniq))
    top = np.argsort(-W, 1)[:, :4]
    W = np.take_along_axis(W, top, 1)
    W /= W.sum(1, keepdims=True)
    return P.astype(np.float32), N.astype(np.float32), np.array(uniq)[top], W.astype(np.float32), tri


def _cells(v, lo, vox):
    """Un vértice por cada cubito que cruza la superficie."""
    n, s = np.array(v.shape), v < 0
    c = [s[x:n[0] - 1 + x, y:n[1] - 1 + y, z:n[2] - 1 + z] for x, y, z in _CORN]
    cnt = sum(a.astype(np.int8) for a in c)
    cells = np.argwhere((cnt > 0) & (cnt < 8))
    cells = cells[np.lexsort((cells[:, 0], cells[:, 2], cells[:, 1], cells[:, 0] // 6, cells[:, 2] // 6))]
    cv = np.stack([v[tuple((cells + o).T)] for o in _CORN], 1)
    acc, num = np.zeros((len(cells), 3), np.float32), np.zeros(len(cells), np.float32)
    for a, b in _EDGES:
        m = (cv[:, a] < 0) != (cv[:, b] < 0)
        t = cv[m, a] / (cv[m, a] - cv[m, b])
        acc[m] += _CORN[a] + t[:, None] * (_CORN[b] - _CORN[a])
        num[m] += 1
    return s, cells, lo + (cells + acc / num[:, None]) * vox


def _tris(s, cells):
    n = s.shape
    ids = np.full(n, -1, np.int64)
    ids[tuple(cells.T)] = np.arange(len(cells))
    quads = []
    for axis in range(3):
        u, w = (axis + 1) % 3, (axis + 2) % 3
        sl0, sl1 = [slice(None)] * 3, [slice(None)] * 3
        sl0[axis], sl1[axis] = slice(0, -1), slice(1, None)
        e = np.argwhere(s[tuple(sl0)] != s[tuple(sl1)])
        e = e[(e[:, u] > 0) & (e[:, w] > 0)]
        du, dw = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[w]
        q = np.stack([ids[tuple((e - o).T)] for o in (0 * du, du, du + dw, dw)], 1)
        flip = ~s[tuple(e.T)]
        q[flip] = q[flip][:, ::-1]
        quads.append(q)
    q = np.concatenate(quads)
    q = q[(q >= 0).all(1)]
    q = q[np.argsort(q.max(1), kind="stable")]  # vecinos seguidos: la GPU reutiliza vértices ya calculados
    return q[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)


def net(v, lo, vox):
    """Malla de un bloque de distancias ya calculado: vértices, normales y triángulos. La usa el taller."""
    s, cells, P = _cells(v, lo, vox)
    # normal: hacia dónde crece la distancia, suavizada entre los ocho vecinos de cada cubito
    g = np.zeros((len(cells), 3), np.float32)
    c = [v[tuple((cells + o).T)] for o in _CORN]
    for i, o in enumerate(_CORN):
        g += (o * 2 - 1) * c[i][:, None]
    m = np.minimum(np.array(v.shape) - 3, np.maximum(1, cells))
    for a in range(3):
        d = np.eye(3, dtype=int)[a]
        for o in _CORN:
            q = m + o
            g[:, a] += .5 * (v[tuple((q + d).T)] - v[tuple((q - d).T)])
    N = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
    return P.astype(np.float32), N.astype(np.float32), _tris(s, cells)
