"""Leer escenas .shl y calcular su ambiente. Lo usan el editor y Dopple Player."""
import base64
import copy
import json
import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImage

import caras
import catalogo as cat
import cielos
import esculpir as esc
import huesos as hu
import motor as mt
import personajes as per

PAPELES = {"": "Nada especial", "Lava": "Lava: si la tocas, vuelves", "Trampolín": "Trampolín", "Moneda": "Moneda: se recoge", "Control": "Punto de control", "Meta": "Meta: aquí se gana", "Salida": "Salida: aquí empiezas"}


def _cara_de(o, cambio):
    """Cambia los nombres de cara de un objeto."""
    o["cara"] = cambio.get(o.get("cara"), o.get("cara", ""))
    if o.get("forma") == "Personaje" and o["texto"].count("|") == 2:
        n, p, c = o["texto"].split("|")
        o["texto"] = "|".join((n, p, cambio.get(c, c)))
    for k in o.get("claves") or []:
        k["cara"] = cambio.get(k.get("cara"), k.get("cara"))


def caras_de(objs):
    """Las caras inventadas que lleva puestas alguien: {nombre: receta}."""
    usa = {o["cara"] for o in objs} | {o["texto"].split("|")[-1] for o in objs if o["forma"] == "Personaje"} | {k["cara"] for o in objs for k in o["claves"]}
    return {n: per.CARAS[n] for n in usa if n not in caras.HECHAS and isinstance(per.CARAS.get(n), dict)}


def imagen(a):
    """PNG en texto. El canal alfa es el relieve, así que va tal cual."""
    a = np.ascontiguousarray(a)
    d = QByteArray()
    b = QBuffer(d)
    b.open(QIODevice.WriteOnly)
    QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888).save(b, "PNG")
    return base64.b64encode(d.data()).decode()


def leer(ruta):
    """Una escena entera, revisada: dict(objs, imagenes, aire, cielos, anim, ambiente, caras). None si no vale."""
    base = cat.objeto("Cubo")
    try:
        d = json.loads(Path(ruta).read_text(encoding="utf-8"))
        cambio, nuevas = {}, []
        for n, r in d.get("caras", {}).items():
            r, n = caras.limpia(r), str(n)[:40]
            m, i = n, 2
            while m in per.CARAS and per.CARAS[m] != r:   # otra distinta con el mismo nombre: las dos se quedan
                m, i = f"{n} {i}", i + 1
            if m not in per.CARAS:
                caras.registra(m, r)
                nuevas.append(m)
            cambio[n] = m
        objs, faltan = [], []
        for o in d["objs"]:
            quien = str(o.get("texto", "")).split("|")[0]
            if o.get("forma") == "Personaje" and quien in per.RETIRADOS:   # un personaje que ya no viene: se abre lo demás
                faltan.append(quien)
                continue
            _cara_de(o, cambio)
            o = {**copy.deepcopy(base), **{k: v for k, v in o.items() if k in base}, "id": next(cat.ids)}
            if o["forma"] == "Esculpido":
                esc.leer(o["arcilla"])
            elif o["forma"] == "Personaje":
                per.partes(o["texto"])
                o["claves"] = hu.valida(o["claves"], o["texto"].split("|")[0]) if o["texto"] != per.TELEFONO else []
            elif o["forma"] not in mt.FORMAS and o["forma"] != "Texto":
                raise ValueError("forma desconocida")
            if len(o["caja"]) != 4 or not all(math.isfinite(x) and x for x in o["caja"][2:]):
                raise ValueError("cara dañada")
            if o["pega"] not in mt.PEGAR or not all(math.isfinite(o[k]) for k in ("tx", "ty", "tg", "escala", "relieve")):
                raise ValueError("textura dañada")
            if not all(math.isfinite(o[k]) for k in ("peso", "rebote", "roce")):
                raise ValueError("física dañada")
            o["peso"], o["papel"] = max(.01, o["peso"]), o["papel"] if o["papel"] in PAPELES else ""
            mt.lineal(o["color"])
            if not all(len(o[k]) == 3 and all(math.isfinite(x) for x in o[k]) for k in ("pos", "rot", "tam")):
                raise ValueError("medidas dañadas")
            objs.append(o)
        imagenes = {}
        for n, b in d.get("imagenes", {}).items():
            im = QImage.fromData(base64.b64decode(b)).convertToFormat(QImage.Format_RGBA8888)
            if not im.isNull() and n not in cat.TEXTURAS:
                imagenes[n] = np.frombuffer(im.constBits(), "u1").reshape(im.height(), im.width(), 4).copy()
        aire = {k: type(v)(d.get("cielo", {}).get(k, v)) for k, v in cielos.NADA.items()}
        suyos = {str(n): cielos.de_texto(x) for n, x in d.get("cielos", {}).items() if n not in cielos.HECHOS}
        if aire["cielo"] and aire["cielo"] not in cielos.HECHOS and aire["cielo"] not in suyos or aire["suelo"] and aire["suelo"] not in cat.TEXTURAS and aire["suelo"] not in imagenes:
            raise ValueError("falta un cielo o un suelo")
        if not all(math.isfinite(v) for v in aire.values() if isinstance(v, float)):
            raise ValueError("cielo dañado")
        for k in ("color_cielo", "color_suelo", "luz_color"):
            aire[k] and mt.lineal(aire[k])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return dict(objs=objs, imagenes=imagenes, aire=aire, cielos=suyos, anim=hu.ajustes(d.get("anim")), faltan=faltan, ambiente=d.get("ambiente") if d.get("ambiente") in cat.AMBIENTES else "Día", caras=nuevas,
                hay_suelo=bool(d.get("hay_suelo", True)))


def cielo(n):
    """Los datos de un cielo de los que trae Dopple."""
    f = cielos.leer(str(Path(__file__).resolve().parent / "arte" / f"cielo_{n}.jpg")) if n in cielos.HECHOS else None
    return f or cielos.hacer(cielos.HECHOS[0] if n not in cielos.HECHOS else n)


def luz_de(ambiente):
    """Hacia dónde está el sol de un ambiente: (dirección, altura) en grados."""
    x, y, z = cat.AMBIENTES[ambiente]["sol"]
    return math.degrees(math.atan2(x, z)) % 360, math.degrees(math.atan2(y, math.hypot(x, z)))


def aire(ambiente, c, f=None):
    """El ambiente con lo que cambia el usuario encima. f: los datos de su cielo, ya en la gráfica."""
    a = dict(cat.AMBIENTES[ambiente])
    if c["cielo"] and f:
        a.update(f["tonos"], estrellas=0, pano="cielo:" + c["cielo"], pano_modo=f["modo"], pano_giro=c["giro"] / 360)
    elif c["color_cielo"]:
        a.update(cielo=c["color_cielo"], horizonte=c["color_cielo"], estrellas=0)
    if c["suelo"]:
        a.update(suelo_tex=c["suelo"], suelo_k=1 / max(.05, c["dibujo"]))
    elif c["color_suelo"]:
        a["suelo"] = c["color_suelo"]
    if c["luz_mia"]:
        g, h = math.radians(c["luz_giro"]), math.radians(max(3, c["luz_alto"]))
        a.update(sol=(math.sin(g) * math.cos(h), math.sin(h), math.cos(g) * math.cos(h)), luz=c["luz_color"] or a["luz"], fsol=a["fsol"] * c["luz_fuerza"], fuerza=a["fuerza"] * c["luz_relleno"])
    a["lamparas"] = c["lamparas"]
    return a


def animadas(objs, t):
    """Matrices de lo que tiene animación sencilla en el instante t; cada grupo se mueve entero."""
    r, hechos = {}, {}
    for o in objs:
        if o["anima"] == "Quieto":
            continue
        k = (o["grupo"] or -o["id"], o["anima"])
        if k not in hechos:
            mn, mx = mt.limites([x for x in objs if (x["grupo"] or -x["id"]) == k[0]])
            c, b = (mn + mx) / 2, np.array([(mn[0] + mx[0]) / 2, mn[1], (mn[2] + mx[2]) / 2])
            alto, m = max(.3, mx[1] - mn[1]), np.eye(4)
            if k[1] == "Girar":
                m[:3, :3] = mt.rotacion((0, t * 60, 0))
            elif k[1] == "Flotar":
                m[1, 3] = (.5 + .5 * math.sin(t * 1.8)) * alto * .16
            elif k[1] == "Saltar":
                s = abs(math.sin(t * 3.4))
                m[1, 3], m[1, 1] = s * alto * .4, .86 + .14 * min(1, s * 3)
            elif k[1] == "Latir":
                m[:3, :3] *= 1 + .07 * math.sin(t * 5)
            elif k[1] == "Balancear":
                m[:3, :3] = mt.rotacion((0, 0, 9 * math.sin(t * 2.2)))
            elif k[1] == "Ir y volver":
                m[0, 3] = math.sin(t * .9) * max(1.5, float(mx[0] - mn[0]) * .8)
            elif k[1] == "Subir y bajar":
                m[1, 3] = (.5 - .5 * math.cos(t * 1.1)) * max(2.0, float(mx[1] - mn[1]) * 1.5)
            eje = c if k[1] == "Latir" else b
            hechos[k] = mt.trasladar(eje) @ m @ mt.trasladar(-eje)
        r[o["id"]] = hechos[k] @ mt.matriz(o)
    return r
