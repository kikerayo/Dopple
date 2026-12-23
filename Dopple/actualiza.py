"""Dopple se pone al día solo: mira si hay una versión nueva en GitHub, la baja, comprueba que ha llegado entera y la coloca la próxima vez que se abre.

Solo funciona en el paquete con .exe. No manda ningún dato: solo pregunta cuál es la última versión.
Nunca toca escenas, ajustes, capturas ni personajes propios.
"""
import hashlib
import json
import os
import shutil
import sys
import threading
import zipfile
from pathlib import Path, PurePosixPath

VERSION = "2.1.0"
REPO = "kikerayo/Dopple"   # "usuario/repositorio"; vacío: no busca nada
ARCHIVO = "Dopple_2_actualizacion.zip"
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
SITIO = RAIZ / "actualizacion"
CASA = Path.home() / ".dopple"
TOPE = 400 << 20
INTOCABLE = ("doppel/ajustes.json", "doppel/capturas/", "doppel/personajes/", "actualizacion/", "runtime/")


def paquete():
    """Si esto es el Dopple con .exe (y no la carpeta donde se programa)."""
    return (RAIZ / "runtime" / "pythonw.exe").exists() and (RAIZ / "Dopple.exe").exists()


def activa():
    return not (CASA / "sin_actualizar").exists()


def pon_activa(si):
    CASA.mkdir(exist_ok=True)
    (CASA / "sin_actualizar").unlink(missing_ok=True) if si else (CASA / "sin_actualizar").touch()


def numero(v):
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("vV").split("."))
    except ValueError:
        return ()


def _vale(n):
    """Si un archivo del zip puede ir donde dice."""
    p = PurePosixPath(n)
    if not p.parts or p.is_absolute() or ".." in p.parts or "\\" in n or ":" in n:
        return False
    if n.lower().startswith(INTOCABLE):
        return False
    return p.parts[0] in ("Dopple", "Doppel") and len(p.parts) > 1 or len(p.parts) == 1 and p.suffix.lower() in (".exe", ".txt")


def _abre(url):
    from urllib.request import Request, urlopen
    return urlopen(Request(url, headers={"User-Agent": "Dopple", "Accept": "application/vnd.github+json" if "api." in url else "*/*"}), timeout=20)


def hay_nueva():
    """dict(version, notas, url, sha) si hay una versión más nueva, o None."""
    if not REPO:
        return None
    with _abre(os.environ.get("DOPPLE_API", "https://api.github.com") + f"/repos/{REPO}/releases/latest") as r:
        d = json.loads(r.read(4 << 20))
    v = numero(d.get("tag_name"))
    if not v or v <= numero(VERSION):
        return None
    a = next((a for a in d.get("assets", []) if a.get("name") == ARCHIVO), None)
    sha = str((a or {}).get("digest") or "")
    if not a or not sha.startswith("sha256:"):   # sin huella no hay forma de saber si llega bien
        return None
    return dict(version=".".join(map(str, v)), notas=str(d.get("body") or "")[:3000], url=a["browser_download_url"], sha=sha[7:].lower())


def lista():
    """La versión que está bajada y esperando a colocarse, o None."""
    try:
        d = json.loads((SITIO / "lista.json").read_text("utf-8"))
        return d if numero(d["version"]) > numero(VERSION) and (SITIO / ARCHIVO).exists() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def baja(n):
    """Descarga n y comprueba su huella. Hasta que no está entera no cuenta."""
    SITIO.mkdir(exist_ok=True)
    tmp, h, total = SITIO / "bajando.tmp", hashlib.sha256(), 0
    try:
        with _abre(n["url"]) as r, open(tmp, "wb") as f:
            while b := r.read(1 << 18):
                total += len(b)
                if total > TOPE:
                    raise ValueError("demasiado grande")
                h.update(b)
                f.write(b)
        if h.hexdigest() != n["sha"]:
            raise ValueError("la descarga no ha llegado bien")
        with zipfile.ZipFile(tmp) as z:
            malos = [x for x in z.namelist() if not x.endswith("/") and not _vale(x)]
            if malos or z.testzip():
                raise ValueError(f"el paquete no es válido: {malos[:3]}")
        (SITIO / "lista.json").unlink(missing_ok=True)
        tmp.replace(SITIO / ARCHIVO)
        (SITIO / "lista.json").write_text(json.dumps({k: n[k] for k in ("version", "notas", "sha")}), "utf-8")
    finally:
        tmp.unlink(missing_ok=True)


def busca(avisa):
    """En segundo plano. Llama a avisa(estado, dato): 'lista', 'al_dia' o 'fallo'."""
    def corre():
        try:
            n, l = hay_nueva(), lista()
            if n and not (l and l["version"] == n["version"]):
                baja(n)
                l = lista()
            avisa("lista", l) if l else avisa("al_dia", None)
        except Exception as e:   # sin internet, GitHub caído, disco lleno...: Dopple sigue igual
            avisa("fallo", str(e))
    threading.Thread(target=corre, daemon=True).start()


def _coloca(l):
    """Pone los archivos nuevos en su sitio; si algo falla, deja todo como estaba."""
    z_ruta, antes = SITIO / ARCHIVO, SITIO / "antes"
    if hashlib.sha256(z_ruta.read_bytes()).hexdigest() != l["sha"]:
        raise ValueError("el archivo ha cambiado")
    if antes.exists():
        shutil.rmtree(antes)
    hechos = []
    with zipfile.ZipFile(z_ruta) as z:
        nombres = [x for x in z.namelist() if not x.endswith("/")]
        if not all(map(_vale, nombres)):
            raise ValueError("el paquete no es válido")
        try:
            for x in nombres:
                d, a = RAIZ / x, antes / x
                nuevo = d.with_name(d.name + ".nuevo")
                d.parent.mkdir(parents=True, exist_ok=True)
                nuevo.write_bytes(z.read(x))
                habia = d.exists()
                if habia:   # un .exe abierto no se puede sobrescribir, pero sí mover
                    a.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(d, a)
                hechos.append((d, a if habia else None))
                os.replace(nuevo, d)
        except BaseException:
            for d, a in reversed(hechos):
                if a:
                    os.replace(a, d)
                else:
                    d.unlink(missing_ok=True)
            for x in nombres:
                (RAIZ / (x + ".nuevo")).unlink(missing_ok=True)
            raise


def aplica(programa):
    """Al arrancar, antes de cargar nada: si hay una versión bajada, la coloca y vuelve a abrir el programa ya nuevo."""
    if not paquete() or not activa() or os.environ.get("DOPPLE_NUEVA"):
        return
    l = lista()
    if not l:
        return
    try:
        _coloca(l)
    except Exception as e:
        SITIO.mkdir(exist_ok=True)
        (SITIO / "fallo.txt").write_text(f"{l['version']}: {e}", "utf-8")
        (SITIO / "lista.json").unlink(missing_ok=True)   # se volverá a bajar; mientras, sigue la de siempre
        return
    (SITIO / "lista.json").unlink(missing_ok=True)
    (SITIO / ARCHIVO).unlink(missing_ok=True)
    (SITIO / "hecha.json").write_text(json.dumps(l), "utf-8")
    import subprocess
    sys.exit(subprocess.call([sys.executable, "-s", "-X", "utf8", os.path.abspath(programa), *sys.argv[1:]], env={**os.environ, "DOPPLE_NUEVA": "1"}))


def recien():
    """La versión que se acaba de colocar, una sola vez."""
    f = SITIO / "hecha.json"
    try:
        d = json.loads(f.read_text("utf-8"))
        f.unlink()
        return d
    except (OSError, ValueError):
        return None
