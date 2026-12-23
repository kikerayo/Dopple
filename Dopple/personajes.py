"""Personajes de Doppel dentro de Dopple: malla con huesos, poses y caras.

Cada archivo de personajes/ lo prepara Doppel con:  python -m doppel.a_dopple <carpeta de Dopple>/personajes
Un personaje en la escena es un objeto con forma "Personaje" y texto "Nombre|Pose|Cara".
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

CARPETA = Path(__file__).resolve().parent / "personajes"
CARAS = {"Normal": "normal", "Guiño": "guino", "Feliz": "feliz", "Hablando": "hablando", "Triste": "triste", "Enfado": "enfadada", "Asombro": "asombro"}
ORDEN = ["Sona", "Katie", "Oliver", "Nova", "Kitsu", "Luna", "Akari", "Vera", "Violeta", "Crush", "R-07", "OMEGA"]
TELEFONO = "iPhone 18 Pro Max"
RETIRADOS = {"Alma"}   # ya no salen, aunque una versión anterior dejara su archivo


@lru_cache(1)
def nombres():
    hay = {f.stem for f in CARPETA.glob("*.npz")} - RETIRADOS
    lista = [n for n in ORDEN if n in hay] + sorted(hay - set(ORDEN))
    return lista + ([TELEFONO] if lista else [])


def olvida():
    """Vuelve a mirar la carpeta: hay un personaje nuevo o cambiado."""
    import huesos
    import tela
    for f in (nombres, _datos, poses, piel, textura, huesos.esqueleto, huesos._pista, huesos._secuencia, huesos._con_tela, tela.cuerpo, tela.prendas):
        f.cache_clear()


def partes(texto):
    """'Sona|Saludo|Feliz' -> (nombre, pose, cara). ValueError si no existe."""
    n, p, c = (texto.split("|") + ["", ""])[:3]
    if n not in nombres():
        raise ValueError("personaje desconocido")
    if n == TELEFONO:
        return n, "", "Normal"
    p, c = p or "Parada", c or "Normal"
    if p not in poses(n) or c not in CARAS:
        raise ValueError("pose o cara desconocida")
    return n, p, c


@lru_cache(8)
def _datos(n):
    with np.load(CARPETA / f"{nombres()[0] if n == TELEFONO else n}.npz") as z:   # todos traen el teléfono
        return {k: z[k] for k in z.files}


@lru_cache(40)
def poses(n):
    with np.load(CARPETA / f"{n}.npz") as z:
        return [str(p) for p in z["poses"]]


@lru_cache(20)
def piel(n):
    """Malla lista para mover con huesos: dict con pos, nor, uv, alfa, hueso, peso, tri y los tramos opaco, teléfono, transparente."""
    d = _datos(n)
    m, k = d["paletas"][poses(n).index("iPhone")][list(d["huesos"]).index("handR")], d["tel_mano"]
    inv = np.linalg.inv(m[:, :3])   # el teléfono, colgado de la mano derecha en reposo
    t = ((d["tel_pos"] @ k[:, :3].T + k[:, 3]) - m[:, 3]) @ inv.T
    tn = d["tel_nor"].astype("f4") @ k[:, :3].T @ inv.T
    h, w, op, nt = np.zeros((len(t), 4), "u1"), np.zeros((len(t), 4), "f4"), int(d["opacos"]), len(t) // 3
    h[:, 0], w[:, 0] = list(d["huesos"]).index("handR"), 1
    import tela
    ropa = tela.prendas(n)   # la ropa suelta no va con los huesos, sino con sus nudos
    hueso, peso = (ropa.hueso, ropa.peso) if ropa else (d["hueso"], d["peso"].astype("f4"))
    alfa = np.ones(len(d["pos"]) + len(t), "f4")
    alfa[np.unique(d["tri"][op:])] = float(d["alfa"])
    una = lambda x: x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
    return dict(pos=np.concatenate([d["pos"], t]).astype("f4"), nor=una(np.concatenate([d["nor"].astype("f4"), tn])).astype("f4"), uv=np.concatenate([d["uv"], d["tel_uv"]]).astype("f4"), alfa=alfa,
                hueso=np.concatenate([hueso, h]), peso=np.concatenate([peso / peso.sum(1, keepdims=True), w]),
                tri=np.concatenate([d["tri"][:op], np.arange(len(t), dtype="u4").reshape(-1, 3) + len(d["pos"]), d["tri"][op:]]).astype("u4"), tramos=(op, nt, len(d["tri"]) - op))


def doblada(n, pal, tel):
    """La malla con los huesos en esa posición, calculada sin la gráfica (para exportar y para saber dónde se hace clic)."""
    s = piel(n)
    op, nt, _ = s["tramos"]
    m = np.einsum("ni,nijk->njk", s["peso"], pal[s["hueso"]])
    q = np.einsum("nij,nj->ni", m[:, :, :3], s["pos"]) + m[:, :, 3]
    nor = np.einsum("nij,nj->ni", m[:, :, :3], s["nor"])
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    tri = s["tri"] if tel else np.concatenate([s["tri"][:op], s["tri"][op + nt:]])
    return q.astype("f4"), nor.astype("f4"), s["uv"], tri, op + nt * bool(tel), float(_datos(n)["alfa"])


def geometria(texto):
    """(posiciones, normales, uv, triángulos, cuántos son opacos, opacidad del resto) con la pose puesta."""
    if "|~" in texto:   # animado: "Sona|~12" es la postura número 12
        import huesos
        n, k = texto.split("|")[:2]
        v = huesos.AHORA.fichas[k]
        return doblada(n, v["pal"], v["tel"])
    n, p, _ = partes(texto)
    d = _datos(n)
    if n == TELEFONO:
        q = d["tel_pos"] * 6   # a tamaño real casi no se vería: seis veces más grande
        q = q - [0, q[:, 1].min(), 0]
        return q.astype("f4"), d["tel_nor"].astype("f4"), d["tel_uv"], np.arange(len(q), dtype="u4").reshape(-1, 3), len(q) // 3, 1.0
    pal = d["paletas"][poses(n).index(p)]
    w = d["peso"].astype("f4") / 255
    w /= w.sum(1, keepdims=True)
    m = np.einsum("ni,nijk->njk", w, pal[d["hueso"]])
    q = np.einsum("nij,nj->ni", m[:, :, :3], d["pos"]) + m[:, :, 3]
    nor = np.einsum("nij,nj->ni", m[:, :, :3], d["nor"].astype("f4"))
    uv, tri, op = d["uv"], d["tri"], int(d["opacos"])
    if p == "iPhone":
        k = d["tel_mano"]
        t = np.arange(len(d["tel_pos"]), dtype="u4").reshape(-1, 3) + len(q)
        q, nor = np.concatenate([q, d["tel_pos"] @ k[:, :3].T + k[:, 3]]), np.concatenate([nor, d["tel_nor"] @ k[:, :3].T])
        uv, tri, op = np.concatenate([uv, d["tel_uv"]]), np.concatenate([tri[:op], t, tri[op:]]), op + len(t)
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    return q.astype("f4"), nor.astype("f4"), uv, tri, op, float(d["alfa"])


def _imagen(png):
    from PySide6.QtGui import QImage
    im = QImage.fromData(png.tobytes()).convertToFormat(QImage.Format_RGBA8888)
    return np.frombuffer(im.constBits(), "u1").reshape(im.height(), im.bytesPerLine())[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def clave_textura(texto):
    n, _, c = partes(texto)
    return f"personaje:{n}|{c}"


@lru_cache(6)
def textura(clave):
    """Imagen RGBA del personaje con esa cara."""
    n, c = clave.removeprefix("personaje:").split("|")
    d = _datos(n)
    a = _imagen(d["atlas"])
    if c != "Normal":
        if isinstance(CARAS[c], str):
            f = _imagen(d["cara_" + CARAS[c]])   # la cara ocupa la esquina de arriba
        else:   # una receta: se pinta ahora
            import caras
            try:
                f = caras.en_personaje(n, CARAS[c], a[:1024, :2048])
            except (KeyError, OSError, RuntimeError):   # personaje hecho con un Doppel antiguo: se queda con la cara normal
                return a
        a[:f.shape[0], :f.shape[1]] = f
    return a
