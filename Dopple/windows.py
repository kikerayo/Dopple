"""Cosas de Windows: icono en la barra de tareas, acceso directo, carpeta del archivo y modo VTuber de Doppel."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
WIN = sys.platform == "win32"
SIN_VENTANA = 0x08000000 if WIN else 0


def identidad():
    """Que la barra de tareas muestre el icono de Dopple y no el de Python."""
    if WIN:
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Dopple.Estudio")
        except (AttributeError, OSError):
            pass


def ver_en_carpeta(ruta):
    if WIN:
        subprocess.Popen(f'explorer /select,"{Path(ruta).resolve()}"')


def acceso_directo(icono, carpeta=None):
    """Crea Dopple.lnk (en el escritorio, si no se dice otra carpeta). Devuelve su ruta o None."""
    guion = """$s=New-Object -ComObject WScript.Shell; $d=$env:DOPPLE_DONDE; if(-not $d){$d=[Environment]::GetFolderPath('Desktop')}
$f=Join-Path $d 'Dopple.lnk'; $l=$s.CreateShortcut($f); $l.TargetPath=$env:DOPPLE_BAT; $l.WorkingDirectory=$env:DOPPLE_AQUI
$l.IconLocation=$env:DOPPLE_ICO; $l.WindowStyle=7; $l.Description='Dopple'; $l.Save(); $f"""
    env = {**os.environ, "DOPPLE_DONDE": str(carpeta or ""), "DOPPLE_BAT": str(AQUI.parent / "Dopple.exe"), "DOPPLE_AQUI": str(AQUI), "DOPPLE_ICO": str(icono)}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", guion], env=env, capture_output=True, text=True, timeout=30, creationflags=SIN_VENTANA)
        f = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        return f if f and not r.stderr.strip() else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def doppel():
    """Carpeta de Doppel, si está al lado de Dopple."""
    for c in (AQUI.parent / "Doppel", AQUI / "Doppel"):
        if (c / "doppel" / "app.py").exists():
            return c
    return None


class Hueco:
    """Ventana hija de Windows, sin que Qt la vea, donde se mete Doppel. (Con un hueco de Qt, el dibujo 3D del estudio salía en blanco.)"""

    def __init__(self, padre):
        import ctypes
        from ctypes import wintypes as wt
        self.u, self.caja, self.a_la_vista = ctypes.WinDLL("user32"), None, False
        self.u.CreateWindowExW.restype = self.u.GetWindow.restype = wt.HWND
        self.u.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, *[ctypes.c_int] * 4, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
        self.u.GetWindow.argtypes = [wt.HWND, wt.UINT]
        self.u.DestroyWindow.argtypes = [wt.HWND]
        self.u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, *[ctypes.c_int] * 4, wt.UINT]
        mezcla = getattr(self.u, "SetThreadDpiHostingBehavior", None)   # para pantallas con el tamaño del texto ampliado
        antes = mezcla(1) if mezcla else None
        self.id = self.u.CreateWindowExW(0, "Static", "", 0x46000000, 0, 0, 64, 64, padre, None, None, None)
        if mezcla:
            mezcla(antes)

    def pon(self, x, y, w, h, visible):
        """Lo coloca encima de su sitio. No se enseña hasta que Doppel ha entrado."""
        visible = bool(visible and self.u.GetWindow(self.id, 5))
        if (x, y, w, h, visible) != (*(self.caja or (None,) * 4), self.a_la_vista):
            self.caja, self.a_la_vista = (x, y, w, h), visible
            self.u.SetWindowPos(self.id, 0, x, y, w, h, 0x10 | (0x40 if visible else 0x80))

    def quita(self):
        self.u.DestroyWindow(self.id)


def vivo(personaje, registro, fondo=None, camara=True, vtuber=False, dentro=None):
    """Arranca Doppel con ese personaje, dentro de la ventana 'dentro' o en la suya. Devuelve el proceso."""
    base = getattr(sys, "_base_executable", "") or sys.executable   # Doppel usa el Python normal, no el entorno de Dopple
    if not Path(base).exists():
        base = shutil.which("python") or "python"
    env = {k: v for k, v in os.environ.items() if k not in ("DOPPLE_LISTO", "VIRTUAL_ENV", "PYTHONHOME", "__PYVENV_LAUNCHER__")}
    args = [base, "-X", "utf8", "-m", "doppel.app", "camara" if camara else "demo", "--avatar", personaje, "--ordenes"]
    args += ["--vtuber"] if vtuber else []
    args += ["--fondo", str(fondo)] if fondo else []
    args += ["--dentro", str(dentro)] if dentro else []
    with open(registro, "wb") as f:
        return subprocess.Popen(args, cwd=doppel(), env=env, creationflags=SIN_VENTANA, stdin=subprocess.PIPE, stdout=f, stderr=f)
