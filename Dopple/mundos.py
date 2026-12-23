"""Los mundos que trae Dopple Player."""
import numpy as np

import catalogo as cat
import cielos
import motor as mt

O = cat.objeto
CONFITE = ("#ff5a4a", "#ffb02e", "#ffe14a", "#5cc85a", "#3aa7ff", "#9b6bff", "#ff7ac0")


def _bloque(x, y, z, a, h, f, color, **k):
    """Un bloque fijo cuya parte de arriba queda a la altura y."""
    return O("Cubo", (x, y - h / 2, z), (a, h, f), color, **{"fijo": 1, "nombre": "Plataforma", "rugoso": .6, **k})


def _moneda(x, y, z):
    return O("Cilindro", (x, y + .75, z), (.62, .12, .62), "#ffcf3a", (90, 0, 0), "Moneda", papel="Moneda", metal=.7, rugoso=.25, luz=.25, fijo=1)


def _control(y, z, n):
    return [_bloque(0, y, z, 4, .8, 3, "#e9f7ff", nombre="Descanso"), O("Cilindro", (0, y + .06, z), (2, .12, 2), "#43d17a", nombre=f"Punto de control {n}", papel="Control", fijo=1, luz=.35),
            O("Cilindro", (1.7, y + 1.1, z + 1.1), (.1, 2.2, .1), "#f4f4f4", fijo=1, nombre="Mástil"), O("Cubo", (1.28, y + 1.9, z + 1.1), (.8, .5, .05), "#43d17a", fijo=1, nombre="Bandera")]


def obby():
    r = [_bloque(0, 0, 0, 6, 1, 6, "#ffd9ec", papel="Salida", nombre="Salida"), O("Texto", (0, 2.9, 5.2), (4.2, 1.1, .5), "#ff5fa8", (0, 180, 0), "Letrero", texto="OBBY", fijo=1, luz=.2)]
    z, y = 5.0, 0.0
    for i in range(6):   # 1. saltos de colores
        y += .32
        r.append(_bloque((-1) ** i * .9, y, z, 1.7, .5, 1.7, CONFITE[i]))
        if i % 2:
            r.append(_moneda((-1) ** i * .9, y, z))
        z += 2.9
    z += .4
    r += _control(y, z, 1)
    z += 1.5
    r.append(_bloque(0, y, z + 7.8, 3.4, .6, 15.6, "#6b5b95", nombre="Pasillo", tex="Piedra"))   # 2. franjas de lava
    for i in range(4):
        q = z + 2 + i * 3.7
        r += [O("Cubo", (0, y + .06, q), (3.4, .14, 1.1), "#ff5a1f", nombre="Lava", papel="Lava", fijo=1, tex="Lava", luz=.8), _moneda(0, y + .9, q)]
    z += 15.6 + 2.6
    r.append(O("Cilindro", (0, y - .2, z), (4.4, .4, 4.4), "#3aa7ff", nombre="Disco que gira", anima="Girar", tex="Rayas" if "Rayas" in cat.TEXTURAS else ""))   # 3. cosas que se mueven
    r += [O("Cubo", (1.5, y + .55, z), (.45, 1.1, .45), "#ff5a4a", nombre="Estorbo", anima="Girar"), _moneda(-1.3, y, z)]
    for x in r[-3:-1]:   # el disco y su estorbo giran juntos
        x["grupo"] = 1
    z += 4.4
    r += [O("Cubo", (0, y - .2, z), (2.4, .4, 2.6), "#ffb02e", nombre="Va y viene", anima="Ir y volver"), _moneda(0, y + .2, z)]
    z += 3.6
    r += [O("Cubo", (0, y - .2, z), (2.3, .4, 2), "#5cc85a", nombre="Sube y baja", anima="Subir y bajar")]
    z += 3.4
    y += 2.2
    r += _control(y, z, 2)
    z += 3.4
    r += [_bloque(0, y, z, 3, .6, 3, "#9b6bff"), O("Cilindro", (0, y + .12, z), (2, .24, 2), "#ff3fa4", nombre="Trampolín", papel="Trampolín", fijo=1, luz=.3), _moneda(0, y + 3.2, z + .8)]   # 4. trampolín
    y += 3.6
    z += 4.2
    r.append(_bloque(0, y, z, 4, .6, 3, "#ffe14a"))
    z += 1.5
    r.append(_bloque(0, y, z + 4, .62, .4, 8, "#ff7ac0", nombre="Barra estrecha"))   # 5. equilibrio
    r += [_moneda(0, y, z + 2.5), _moneda(0, y, z + 5.5)]
    z += 8
    r += _control(y, z + 1.5, 3)
    z += 3
    r.append(_bloque(0, y, z + 4, 5, .6, 8, "#c9b38c", nombre="Almacén", tex="Tablas"))   # 6. muro de cajas: se atraviesa a empujones
    for f in range(3):
        for i in range(5):
            r.append(O("Cubo", (-2 + i, y + .49 + f * .97, z + 4), (.96,) * 3, "#ffffff", nombre="Caja", tex="Madera", peso=.2))
    z += 8
    r.append(O("Rampa", (0, y + .7, z + 2), (4, 1.4, 4), "#8fd0ff", (0, -90, 0), "Rampa", fijo=1))
    y += 1.4
    z += 4
    r += [_bloque(0, y, z + 3, 7, 1, 6, "#ffd9ec"), O("Cilindro", (0, y + .1, z + 3.4), (2.6, .2, 2.6), "#ffd23f", nombre="Meta", papel="Meta", fijo=1, metal=.6, luz=.4),
          O("Estrella", (0, y + 3, z + 3.4), (1.6, 1.6, .5), "#ffd23f", nombre="Estrella", anima="Girar", luz=.6)]
    for x, n in ((-2.4, "Sona"), (2.4, "Kitsu")):
        o = O("Personaje", (x, 0, z + 4.6), (1.5,) * 3, "#ffffff", (0, 180, 0), n, texto=f"{n}|Saludo|Feliz", rugoso=.7, fijo=1)
        o["pos"][1] = y - float(mt.limites([o])[0][1])
        r.append(o)
    return dict(objs=r, ambiente="Caramelo", aire=dict(cielos.NADA), hay_suelo=False)


def parque():
    r = [_bloque(0, .02, 0, 4, .04, 4, "#ffffff", papel="Salida", nombre="Salida")]
    for f in range(6):   # pirámide de cajas
        for i in range(6 - f):
            r.append(O("Cubo", (-7 + i * 1.02 + f * .51, .5 + f, 8), (1, 1, 1), CONFITE[(i + f) % 7], nombre="Caja", peso=.35))
    for i in range(10):   # bolos y su bola
        f = int((8 * i + 1) ** .5 - 1) // 2
        r.append(O("Cápsula", (7 + (i - f * (f + 1) / 2 - f / 2) * 1.0, .8, 9 + f * .9), (.5, 1.6, .5), "#ffffff", nombre="Bolo", peso=.3))
    r.append(O("Esfera", (7, .6, 2), (1.2,) * 3, "#3a3a4a", nombre="Bola de bolos", peso=1.4, metal=.5, rugoso=.2))
    for i in range(12):   # dominó
        r.append(O("Cubo", (-9, 1.1, -2 - i * .8), (1.1, 2.2, .24), CONFITE[i % 7], nombre="Ficha", peso=.5, rebote=0, roce=.25))
    for i, (x, z) in enumerate(((3, -4), (5, -5), (4, -7), (2, -6))):
        r.append(O("Esfera", (x, .7 + i * .1, z), (1.3,) * 3, CONFITE[i * 2 % 7], nombre="Pelota", peso=.12, rebote=.85))
    r += [O("Cilindro", (0, .15, -10), (3, .3, 3), "#ff3fa4", nombre="Trampolín", papel="Trampolín", fijo=1, luz=.3), _bloque(0, 4, -15, 5, .5, 4, "#9b6bff"), _moneda(0, 4, -15), _moneda(-1.4, 4, -15), _moneda(1.4, 4, -15),
          O("Cubo", (9, 1.2, -9), (4, .3, 8), "#8fd0ff", (18, 0, 0), "Rampa", fijo=1), O("Cilindro", (0, .2, 14), (6, .4, 6), "#3aa7ff", nombre="Tiovivo", anima="Girar"), O("Esfera", (13, 1, 0), (2, 2, 2), "#ffffff", nombre="Bola gigante", peso=.08, rebote=.6)]
    for a in range(0, 360, 45):
        x, z = 20 * np.sin(np.radians(a + 20)), 20 * np.cos(np.radians(a + 20))
        r += [{**o, "fijo": 1, "grupo": 10 + a} for o in cat.mover(cat.pino(), float(x), float(z))]
    r.append(_moneda(-9, 2.4, -2 - 11 * .8))
    return dict(objs=r, ambiente="Día", aire=dict(cielos.NADA), hay_suelo=True)


def plantilla(n, ambiente="Día"):
    """Una plantilla del editor, quieta, para pasear."""
    r = cat.PLANTILLAS[n]()
    mn, mx = mt.limites(r)
    k = max(1.0, 26 / float(max(mx - mn)))   # a la medida del personaje
    for o in r:
        o.update(fijo=1, pos=[x * k for x in o["pos"]], tam=[x * k for x in o["tam"]])
    base = max(r, key=lambda o: float(np.prod((mt.limites([o])[1] - mt.limites([o])[0])[[0, 2]])))   # el suelo de la plantilla, a ras del de verdad
    y = float(mt.limites([base])[1][1]) - .03
    for o in r:
        o["pos"][1] -= y
    r.append(O("Cubo", (0, -.05, float(mx[2]) * k + 3), (2, .1, 2), "#ffffff", nombre="Salida", papel="Salida", fijo=1))
    return dict(objs=r, ambiente=ambiente, aire=dict(cielos.NADA), hay_suelo=True)


MUNDOS = {"Obby de colores": obby, "Parque de la física": parque}
if "Ciudad" in cat.PLANTILLAS:
    MUNDOS["Ciudad"] = lambda: plantilla("Ciudad")
