"""Exporta un personaje a .glb (Blender) con esqueleto, pesos y texturas.

Uso, desde la carpeta de Doppel:  python -m doppel.exportar Sona
"""
import json
import struct
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pygame

from . import creador, gl, render, rig
from .solve import ONE, Body

LINE = .0024  # grosor del contorno, en metros
OUT = Path(__file__).resolve().parent.parent / "exportados"
FACES = {  # párpado izq., der., mirada x, y, cejas, enfado, boca abierta, sonrisa, morritos, cariño
    "normal": (0, 0, 0, 0, .1, 0, 0, .45, 0, 0), "guino": (1, 0, 0, 0, .5, 0, .65, 1, 0, 0), "feliz": (1, 1, 0, 0, .5, 0, .5, 1, 0, 1),
    "hablando": (0, 0, 0, 0, .2, 0, .6, .5, 0, 0), "triste": (.2, .2, 0, -.4, .9, 0, 0, -.8, 0, 0), "enfadada": (.1, .1, 0, 0, 0, 1, 0, -.8, 0, 0), "asombro": (0, 0, 0, .1, 1, 0, .5, 0, .5, 0)}
VS = """
layout(location=0) in vec3 aP; layout(location=1) in vec3 aN; layout(location=2) in vec2 aT;
out vec3 vW,vN,vL,vLN; void main(){ vW=vL=aP; vN=vLN=aN; gl_Position=vec4(aT.x*2.-1.,1.-aT.y*2.,0.,1.); }
"""


def fuente():
    """El mismo shader del juego, cortado justo antes de la luz: deja el color puro."""
    cut = "  float nl=dot(N,uSun)"
    assert render.FS_BODY.count(cut) == 1
    return render.FS_BODY.replace(cut, "  if(uTime>-1.){ o=vec4(clamp(c,0.,1.),.5+.5*gA); return; }\n" + cut)


def bake_program():
    return gl.Program(VS, fuente(), "textura")


def unwrap(p):
    """Proyección plana. Mitad izquierda de la textura: de frente; derecha: de espaldas.
    Los zapatos usan seis casillas: delante, detrás, arriba / abajo, izquierda, derecha."""
    v, tri = p["data"], p["index"].reshape(-1, 3)
    if p["mat"]["deco"] == 30:   # disco: en la textura, a lo ancho va de dentro a fuera; una hoja basta
        n, lado = len(v) // 2, len(v) // 10
        ix = np.concatenate([np.r_[k * lado:(k + 1) * lado, k * lado] for k in range(5)])   # se repite el primero para cerrar la vuelta
        r = np.linalg.norm(v[:n, :3] - v[:n, :3].mean(0), axis=1)[ix]
        u = np.stack([.02 + .96 * (r - r.min()) / np.ptp(r), .02 + .96 * np.tile(np.linspace(0, 1, lado + 1), 5)], 1)
        i, j = np.meshgrid(np.arange(4), np.arange(lado), indexing="ij")
        b = (i * (lado + 1) + j).ravel()
        t = np.concatenate([np.stack([b, b + 1, b + lado + 2], 1), np.stack([b, b + lado + 2, b + lado + 1], 1)])
        return v[ix], u.astype(np.float32), t.astype(np.uint32)
    P = v[:, :3]
    a, b, c = (P[tri[:, i]] for i in range(3))
    n = np.cross(b - a, c - a)
    if (n * v[tri[:, 0], 3:6]).sum() < 0:
        n = -n
    if p["mat"]["deco"] == 21:
        k = np.abs(n).argmax(1)
        s = n[np.arange(len(n)), k] < 0
        cell, grid = np.select([(k == 2) & ~s, (k == 2) & s, (k == 1) & ~s, (k == 1) & s, (k == 0) & s], [0, 1, 2, 3, 4], 5), (3, 2)
        views = [(0, 1, 2, 1), (0, 1, 2, -1), (0, 2, 1, 1), (0, 2, 1, -1), (2, 1, 0, -1), (2, 1, 0, 1)]
    else:
        cell, grid = (n[:, 2] < 0).astype(int), (2, 1)
        views = [(0, 1, 2, 1), (0, 1, 2, -1)]
    lo, hi = P.min(0), P.max(0)
    data, uv, idx, off = [], [], [], 0
    for g, (x, y, depth, sign) in enumerate(views):
        t = tri[cell == g]
        if not len(t):
            continue
        t = t[np.argsort(P[t].mean(1)[:, depth] * sign)]  # lo más visible se pinta al final
        use, inv = np.unique(t, return_inverse=True)
        q = (P[use] - lo) / (hi - lo)
        qx = 1 - q[:, x] if sign < 0 and x == 0 else q[:, x]
        uv.append(np.stack([(g % grid[0] + .02 + .96 * qx) / grid[0], (g // grid[0] + .02 + .96 * (1 - q[:, y])) / grid[1]], 1))
        data.append(v[use])
        idx.append(inv.reshape(-1, 3) + off)
        off += len(use)
    return np.concatenate(data), np.concatenate(uv).astype(np.float32), np.concatenate(idx).astype(np.uint32)


def bake(prog, avatar, p, data, uv, idx, face, size, extra=(0,) * 8):
    """Devuelve la textura BGR de una pieza (BGRA si es de las que se ven a franjas transparentes)."""
    w, h = size
    m, f = p["mat"], avatar["face"]
    t = gl.Target(w, h, 0, 0x8058)
    t.bind()
    for cap in (0x0B71, 0x0B44, 0x0BE2):
        gl.glDisable(cap)
    gl.glClearColor(0, 0, 0, 0)
    gl.glClear(0x4000)
    mesh = gl.Mesh(np.concatenate([data[:, :6], uv], 1), [3, 3, 2], idx)
    a = avatar["accent"]
    render.load_art(avatar.get("arte") or render.EYES[max(0, render.eye_type(f))]).bind(1)
    gl.glActiveTexture(0x84C0)
    prog.use(uCol=m["color"], uCol2=m["color2"], uGrad=m["grad"], uDeco=m["deco"], uFace=0 if m["face"] == 7 else m["face"],  # las cejas del fleco son solo del juego
             uGloss=0., uGlow=0., uTime=0., uArt=1, uEyeT=render.eye_type(f), uFlip=0., uBeat=0., uPsy=0., uAl=1.,
             uEye=(0., 1., 4.), uAcc=rig.pal(a), uF=np.asarray(face, np.float32), uX=np.asarray(extra, np.float32), uIris=f["iris"], uIris2=f["iris2"], uBrow=f["brow"], uEP=f["eye"], uES=f["size"], uEk=f.get("ek", (1., 1.)), uTr=f.get("tr", (0., 0., 0., 1.)))
    mesh.draw()
    buf = np.empty((h, w, 4), np.uint8)
    gl.glPixelStorei(0x0D05, 1)
    gl.glReadPixels(0, 0, w, h, 0x80E1, 0x1401, gl.ptr(buf))
    mesh.free()
    t.free()
    buf = buf[::-1]
    im, on = buf[:, :, :3].copy(), (buf[:, :, 3] > 127).astype(np.uint8)
    for _ in range(12):  # sangrado: evita líneas negras en los bordes
        n = cv2.dilate(on, np.ones((3, 3), np.uint8))
        s, k = cv2.blur(im.astype(np.float32) * on[:, :, None], (3, 3)), cv2.blur(on.astype(np.float32), (3, 3))
        new = (n > 0) & (on == 0)
        im[new] = (s[new] / np.maximum(k[new], 1e-6)[:, None]).clip(0, 255)
        on = n
    im[on == 0] = np.array(m["color"][::-1]) * 255
    if m["deco"] == 30:
        im = np.dstack([im, (buf[:, :, 3].astype(int) * 2 - 255).clip(0, 255).astype(np.uint8)])
        im[:, :11] = 0, 0, 0, 0   # bordes limpios
        im[:, -10:] = 0, 0, 0, 0
    return im


def bone(n):
    """armL -> arm.L, el nombre que Blender entiende para trabajar en espejo."""
    return f"{n[:-1]}.{n[-1]}" if n[-1] in "LR" else n


def export(name):
    who = {n.lower(): i for i, n in enumerate(rig.NAMES)}[name.lower()]
    avatar = creador.fija(rig.build(who))
    name = avatar["name"]
    body = Body(avatar)
    rest = dict.fromkeys(body.names, ONE)
    for _ in range(400):
        body.step(rest, np.zeros(3), 0., 1 / 60)
    pal = body.palette().reshape(-1, 3, 4)
    pos = body.pos.astype(np.float32)
    prog = bake_program()
    folder = OUT / name
    (folder / "caras").mkdir(parents=True, exist_ok=True)
    blob, views, acc, images, textures, mats, meshes, nodes = bytearray(), [], [], [], [], [], [], []

    def view(raw, target=None):
        while len(blob) % 4:
            blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(raw), **({"target": target} if target else {})))
        blob.extend(raw)
        return len(views) - 1

    def accessor(a, kind, comp, target=None, **kw):
        acc.append(dict(bufferView=view(a.tobytes(), target), componentType=comp, count=len(a) if kind != "SCALAR" else a.size, type=kind, **kw))
        return len(acc) - 1

    nj = len(body.names)
    for i, n in enumerate(body.names):
        p = body.parent[i]
        kids = [k for k in range(nj) if body.parent[k] == i]
        nodes.append(dict(name=bone(n), translation=[float(x) for x in (pos[i] - pos[p] if p >= 0 else pos[i])], **({"children": kids} if kids else {})))
    roots = [i for i in range(nj) if body.parent[i] < 0]
    tris, hull, hull_n = 0, [], 0
    for p in avatar["parts"]:
        m = p["mat"]
        if m.get("only") == "adulta":
            continue
        data, uv, idx = unwrap(p)
        big = m["face"] or m["deco"] in (18, 19, 20, 21, 25, 26, 27, 28, 29, 31, 32) or p["name"] == "hair"
        size = (2048, 1024) if big else (512, 256)
        im = bake(prog, avatar, p, data, uv, idx, FACES["normal"], size)
        if p["name"] == "face":
            for f, v in FACES.items():
                cv2.imwrite(str(folder / "caras" / f"{f}.png"), bake(prog, avatar, p, data, uv, idx, v, size))
        images.append(dict(name=p["name"], mimeType="image/png", bufferView=view(cv2.imencode(".png", im, [cv2.IMWRITE_PNG_COMPRESSION, 9])[1].tobytes())))
        textures.append(dict(source=len(images) - 1, sampler=0))
        al = m.get("alpha")
        mats.append(dict(name=p["name"], doubleSided=True, pbrMetallicRoughness=dict(baseColorTexture=dict(index=len(textures) - 1), metallicFactor=0., roughnessFactor=float(1 - .6 * m["gloss"]),
                                                                                    **({"baseColorFactor": [1, 1, 1, al]} if al else {})), **({"alphaMode": "BLEND"} if al else {})))
        J, W = data[:, 6:10].round().astype(int), data[:, 10:14].astype(np.float64)
        W = W / W.sum(1, keepdims=True)
        M = np.einsum("ni,nijk->njk", W, pal[J])
        P = (np.einsum("nij,nj->ni", M[:, :, :3], data[:, :3]) + M[:, :, 3]).astype(np.float32)
        N = np.einsum("nij,nj->ni", M[:, :, :3], data[:, 3:6])
        N = (N / np.linalg.norm(N, axis=1, keepdims=True)).astype(np.float32)
        w8 = np.floor(W * 255).astype(int)
        w8[np.arange(len(w8)), W.argmax(1)] += 255 - w8.sum(1)
        J = np.where(w8 > 0, J, 0)
        a, b, c = (P[idx[:, i]] for i in range(3))
        if (np.cross(b - a, c - a) * N[idx[:, 0]]).sum() < 0:
            idx = idx[:, ::-1]
        idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])]
        tris += len(idx)
        if m["line"]:  # contorno: copia un poco inflada y del revés, de la que solo se ve el borde
            hull.append((P + N * LINE * m["line"], -N, J, w8, idx[:, ::-1] + hull_n))
            hull_n += len(P)
        attrs = dict(POSITION=accessor(P, "VEC3", 5126, 34962, min=P.min(0).tolist(), max=P.max(0).tolist()), NORMAL=accessor(N, "VEC3", 5126, 34962), TEXCOORD_0=accessor(uv, "VEC2", 5126, 34962),
                     JOINTS_0=accessor(J.astype(np.uint8), "VEC4", 5121, 34962), WEIGHTS_0=accessor(w8.astype(np.uint8), "VEC4", 5121, 34962, normalized=True))
        small = len(P) < 65535
        ia = accessor(idx.astype(np.uint16 if small else np.uint32).ravel(), "SCALAR", 5123 if small else 5125, 34963)
        meshes.append(dict(name=p["name"], primitives=[dict(attributes=attrs, indices=ia, material=len(mats) - 1)]))
        nodes.append(dict(name=f"{name}_{p['name']}", mesh=len(meshes) - 1, skin=0))
    if hull:
        P, N, J, w8, idx = (np.concatenate(x) for x in zip(*hull))
        tris += len(idx)
        mats.append(dict(name="contorno", doubleSided=False, pbrMetallicRoughness=dict(baseColorFactor=[.012, .006, .014, 1], metallicFactor=0., roughnessFactor=1.), extensions=dict(KHR_materials_unlit={})))
        attrs = dict(POSITION=accessor(P.astype(np.float32), "VEC3", 5126, 34962, min=P.min(0).tolist(), max=P.max(0).tolist()), NORMAL=accessor(N.astype(np.float32), "VEC3", 5126, 34962),
                     JOINTS_0=accessor(J.astype(np.uint8), "VEC4", 5121, 34962), WEIGHTS_0=accessor(w8.astype(np.uint8), "VEC4", 5121, 34962, normalized=True))
        meshes.append(dict(name="contorno", primitives=[dict(attributes=attrs, indices=accessor(idx.astype(np.uint32).ravel(), "SCALAR", 5125, 34963), material=len(mats) - 1)]))
        nodes.append(dict(name=f"{name}_contorno", mesh=len(meshes) - 1, skin=0))
    ibm = np.tile(np.eye(4, dtype=np.float32), (nj, 1, 1))
    ibm[:, 3, :3] = -pos  # glTF guarda las matrices por columnas
    skin = dict(name=name, joints=list(range(nj)), skeleton=roots[0], inverseBindMatrices=accessor(ibm, "MAT4", 5126))
    nodes.append(dict(name=name, children=roots + list(range(nj, len(nodes)))))
    while len(blob) % 4:
        blob.append(0)
    doc = dict(extensionsUsed=["KHR_materials_unlit"], asset=dict(version="2.0", generator="Doppel"), scene=0, scenes=[dict(nodes=[len(nodes) - 1])], nodes=nodes, meshes=meshes, skins=[skin], materials=mats, textures=textures, images=images,
               samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    glb = folder / f"{name}.glb"
    glb.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
    (folder / "LEEME.txt").write_text(f"""{name}, modelo 3D exportado desde Doppel

Abrir en Blender: Archivo > Importar > glTF 2.0 (.glb/.gltf) y elige {name}.glb.
Para ver los colores: arriba a la derecha, modo "Vista previa de material" (tecla Z).
Para posarla: selecciona el esqueleto y pulsa Ctrl+Tab (Modo Pose).

Cambiar la cara: en el material "face", cambia la imagen por una de la carpeta "caras".
Cada pieza (pelo, gorro, vestido...) es un objeto aparte con su propia textura.
En cada textura, la mitad izquierda es la parte de delante y la derecha, la de atrás
(los zapatos tienen seis casillas, una por lado).

El contorno negro es el objeto "{name}_contorno": escóndelo si no lo quieres, o cambia el color
de su material. Si lo ves todo negro, activa "Backface Culling" en el material "contorno".

Las luces y los poderes son de la app y no van en el modelo.
""" + ("\nPersonaje de @NosiaDelia.\n" if name == "Sona" else ""), encoding="utf-8-sig")
    z = OUT / f"{name}_Blender.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as f:
        for x in sorted(folder.rglob("*")):
            if x.is_file():
                f.write(x, Path(name) / x.relative_to(folder))
    print(f"{glb.name}: {len(avatar['parts'])} piezas, {tris} triángulos, {nj} huesos, {glb.stat().st_size / 1e6:.1f} MB. Zip: {z.stat().st_size / 1e6:.1f} MB")
    return glb


def main():
    creador.carga()
    names = {n.lower() for n in rig.NAMES}
    if len(sys.argv) != 2 or sys.argv[1].lower() not in names:
        print("Uso: python -m doppel.exportar <personaje>\nPersonajes:", ", ".join(rig.NAMES))
        return 1
    pygame.display.init()
    for k, v in ((pygame.GL_CONTEXT_MAJOR_VERSION, 3), (pygame.GL_CONTEXT_MINOR_VERSION, 3), (pygame.GL_CONTEXT_PROFILE_MASK, 1)):
        pygame.display.gl_set_attribute(k, v)
    pygame.display.set_mode((64, 64), pygame.OPENGL | pygame.HIDDEN)
    gl.load()
    vao = gl.gen("VertexArrays")
    gl.glBindVertexArray(vao)
    export(sys.argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
