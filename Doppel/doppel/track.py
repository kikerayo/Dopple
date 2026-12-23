"""Fuentes de imagen y seguimiento de cuerpo, manos y cara en hilos paralelos.

Todo sale en el espacio del avatar: x a la derecha de la imagen, y hacia arriba,
z hacia la cámara. Con esos ejes el avatar mira al espectador.
"""
import http.server
import math
import re
import secrets
import socket
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from .musica import Music

MODELS = Path(__file__).resolve().parent.parent / "modelos"
FLIP = np.array([1, -1, -1], np.float32)


class Packet:
    """Última lectura de cada detector; cada parte lleva su propia hora."""

    def __init__(self):
        self.pose = self.pose_img = self.face_R = self.face_px = None
        self.blend, self.hands, self.hands_px = {}, {}, {}
        self.t_pose = self.t_face = self.t_phone = -9.0
        self.phone_side = "R"
        self.t_hand = {"L": -9.0, "R": -9.0}
        self.aspect = 4 / 3


# ---------------------------------------------------------------- fuentes

class Source:
    live = True

    def __init__(self):
        self.frame, self.id, self.error, self.stop = None, 0, "", False
        self.cond = threading.Condition()
        self.thread = threading.Thread(target=self._guard, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def _guard(self):
        try:
            self.run()
        except Exception as e:
            self.error = str(e)

    def push(self, frame):
        h, w = frame.shape[:2]
        if max(h, w) > 960:
            k = 960 / max(h, w)
            frame = cv2.resize(frame, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
        with self.cond:
            self.frame, self.id = frame, self.id + 1
            self.cond.notify_all()

    def wait(self, last, timeout=0.3):
        with self.cond:
            self.cond.wait_for(lambda: self.id != last or self.stop, timeout)
            return self.frame, self.id

    def close(self):
        self.stop = True
        with self.cond:
            self.cond.notify_all()


class Camera(Source):
    def __init__(self, index):
        super().__init__()
        self.index, self.name = index, f"Cámara {index}"

    def run(self):
        cap = None
        for api in (cv2.CAP_DSHOW, cv2.CAP_MSMF):
            cap = cv2.VideoCapture(self.index, api)
            if cap.isOpened():
                break
            cap.release()
        else:
            self.error = f"No hay cámara en el número {self.index}"
            return
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        bad = 0
        try:
            while not self.stop:
                ok, f = cap.read()
                if ok:
                    bad = 0
                    self.push(f)
                else:
                    bad += 1
                    time.sleep(0.03)
                    if bad > 60:
                        self.error = "La cámara dejó de enviar imagen"
                        return
        finally:
            cap.release()


class Video(Source):
    """Archivo de vídeo en bucle con su música, o flujo de red (http/rtsp)."""
    LAG = .12  # lo que tarda el avatar en copiar un cuadro: la música sale ese rato después

    def __init__(self, path):
        super().__init__()
        self.path = str(path)
        self.net = "://" in self.path
        self.name = "Red" if self.net else Path(self.path).name
        self.music, self.note, self.paused, self.t0 = None, "", False, None

    def sound(self, now):
        """(muestras, segundo) que suena ahora mismo, para las grabaciones."""
        if self.music and self.music.ok and self.t0 and not self.paused:
            return self.music.pcm, now - self.t0 - self.LAG
        return None, None

    def beat(self, now):
        return self.music.beat(now - self.t0 - self.LAG) if self.music and self.t0 and not self.paused else 0.

    def run(self):
        if not self.net:
            cap = cv2.VideoCapture(self.path)
            ok = cap.isOpened()
            cap.release()
            if not ok:
                self.error = "No pude abrir ese vídeo"
                return
            self.note = "Preparando la música…"
            try:
                self.music = Music(self.path)
            except Exception:
                self.music = None  # sin sonido, pero que baile
            self.note = "¡A bailar!" if self.music and self.music.ok else "¡A bailar! (no encontré sonido en este vídeo)"
        try:
            while not self.stop and self.once():
                pass
        finally:
            if self.music:
                self.music.stop()

    def hold(self, f):
        """Pausa: repite el cuadro para que el avatar se quede en la pose."""
        t = time.perf_counter()
        if self.music:
            self.music.pause(True)
        while self.paused and not self.stop:
            self.push(f)
            time.sleep(.1)
        if self.music and not self.stop:
            self.music.pause(False)
        self.t0 += time.perf_counter() - t

    def once(self):
        """Una pasada entera del vídeo; False si no se puede seguir."""
        cap = cv2.VideoCapture(self.path)
        if not cap.isOpened():
            self.error = "Ese enlace no es un vídeo directo: descárgalo y arrástralo aquí" if self.net else "No pude abrir ese vídeo"
            return False
        fps = cap.get(cv2.CAP_PROP_FPS)
        fps = fps if 1 < fps < 241 else 30
        n, at, first, playing, shown = 0, 0., None, False, 0.
        if self.music:
            self.music.stop()
        while not self.stop and cap.grab():
            n += 1
            if self.t0 is None or n == 1:
                self.t0 = time.perf_counter()
            if not self.net:
                ms = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000  # hora real del cuadro: los vídeos de móvil no van a ritmo fijo
                first = ms if first is None else first
                at = ms - first if ms - first > at else at + 1 / fps
                while (lag := self.t0 + at - time.perf_counter()) > 0 and not self.stop:
                    if self.music and not playing and at - lag >= self.LAG:
                        playing = True
                        self.music.play()
                    time.sleep(min(lag, .01))
                if self.music and not playing and at >= self.LAG:
                    playing = True
                    self.music.play()
                if lag < -.1 and at - shown < .5:
                    continue  # vamos tarde: salta el cuadro sin decodificarlo del todo
                shown = at
            ok, f = cap.retrieve()
            if not ok:
                continue
            self.push(f)
            if self.paused:
                self.hold(f)
        cap.release()
        if n == 0:
            self.error = "El vídeo no tiene imagen"
        return n > 0


class Phone(Source):
    """Recibe JPEG de la app Android Kat Vision Phone Cam (o de cualquier POST)."""

    def __init__(self):
        super().__init__()
        self.name, self.key, self.url, self.view = "Móvil", secrets.token_hex(12), "", b""

    def run(self):
        src = self

        class H(http.server.BaseHTTPRequestHandler):
            timeout = 3

            def log_message(self, *_):
                pass

            def reply(self, code, data=b"", kind="text/plain"):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def route(self):
                m = re.fullmatch(r"/([0-9a-f]+)/([\w-]*)", self.path.split("?")[0])
                return m[2] if m and secrets.compare_digest(m[1], src.key) else None

            def do_GET(self):
                r = self.route()
                if r == "frame":
                    self.reply(200 if src.view else 204, src.view, "image/jpeg")
                elif r == "":
                    self.reply(200, "Pega este enlace en la app Phone Cam.".encode(), "text/plain; charset=utf-8")
                else:
                    self.reply(404)

            def do_POST(self):
                r = self.route()
                try:
                    size = int(self.headers.get("Content-Length", 0))
                except ValueError:
                    size = -1
                if r is None or not 0 <= size <= 600_000:
                    self.close_connection = True
                    return self.reply(404)
                body = self.rfile.read(size)
                if r == "camera":
                    f = cv2.imdecode(np.frombuffer(body, np.uint8), cv2.IMREAD_COLOR) if body else None
                    if f is None:
                        return self.reply(400)
                    src.push(f)
                self.reply(204)

        with http.server.ThreadingHTTPServer(("0.0.0.0", 0), H) as srv:
            srv.daemon_threads = True
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("192.0.2.1", 9))  # no envía nada: solo elige la interfaz de red
                ip = s.getsockname()[0]
            except OSError:
                ip = "127.0.0.1"
            finally:
                s.close()
            self.url = f"http://{ip}:{srv.server_address[1]}/{self.key}/"
            srv.timeout = 0.25
            while not self.stop:
                srv.handle_request()


# ---------------------------------------------------------------- detectores

class Tracker:
    def __init__(self, lite=False):
        self.packet, self.lock = Packet(), threading.Lock()
        self.source, self.fps, self.ready, self.error = None, {}, set(), ""
        self.quit = False
        self.lite, self.look, self.box = lite, False, None  # look: buscar un teléfono; box: dónde está
        for fn in (self._pose, self._hands, self._face, self._phone):
            threading.Thread(target=self._guard, args=(fn,), daemon=True).start()

    def _guard(self, fn):
        try:
            fn()
        except Exception as e:
            self.error = f"{fn.__name__[1:]}: {e}"

    def set_source(self, src):
        old, self.source = self.source, src
        if old:
            old.close()
        with self.lock:
            self.packet = Packet()
        if src:
            src.start()

    def _frames(self, key):
        """Cuadros nuevos para un detector, sin acumular retraso."""
        import mediapipe as mp
        self.ready.add(key)
        last, seen, stamp = 0, None, 0
        while not self.quit:
            src = self.source
            if src is None:
                time.sleep(0.05)
                continue
            if src is not seen:
                last, seen = 0, src
            f, i = src.wait(last)
            if f is None or i == last:
                continue
            last, t0 = i, time.perf_counter()
            stamp = max(stamp + 1, int(t0 * 1000))
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
            yield img, stamp, t0, f.shape[1] / f.shape[0], src
            dt = time.perf_counter() - t0
            self.fps[key] = self.fps.get(key, 1 / dt) * 0.9 + 0.1 / dt

    @staticmethod
    def _base(name):
        import mediapipe as mp
        # Buffer en vez de ruta: MediaPipe falla con rutas que llevan acentos.
        return mp.tasks.BaseOptions(model_asset_buffer=(MODELS / name).read_bytes())

    def _pose(self):
        import mediapipe as mp
        V = mp.tasks.vision
        opt = V.PoseLandmarkerOptions(
            base_options=self._base("pose_landmarker_lite.task" if self.lite else "pose_landmarker_full.task"),
            running_mode=V.RunningMode.VIDEO, num_poses=1, min_tracking_confidence=0.6)
        with V.PoseLandmarker.create_from_options(opt) as det:
            for img, ms, t, asp, src in self._frames("pose"):
                r = det.detect_for_video(img, ms)
                if not r.pose_world_landmarks or src is not self.source:
                    continue
                w = np.array([[p.x, p.y, p.z, p.visibility] for p in r.pose_world_landmarks[0]], np.float32)
                w[:, :3] *= FLIP
                im = np.array([[p.x, p.y] for p in r.pose_landmarks[0]], np.float32)
                with self.lock:
                    k = self.packet
                    k.pose, k.pose_img, k.t_pose, k.aspect = w, im, t, asp

    def _hands(self):
        import mediapipe as mp
        V = mp.tasks.vision
        opt = V.HandLandmarkerOptions(base_options=self._base("hand_landmarker.task"),
                                      running_mode=V.RunningMode.VIDEO, num_hands=2,
                                      min_hand_detection_confidence=0.55, min_tracking_confidence=0.55)
        with V.HandLandmarker.create_from_options(opt) as det:
            for img, ms, t, asp, src in self._frames("manos"):
                r = det.detect_for_video(img, ms)
                if src is not self.source:
                    continue
                found = []
                for im, w, side in zip(r.hand_landmarks, r.hand_world_landmarks, r.handedness):
                    found.append((np.array([[p.x, p.y] for p in im], np.float32),
                                  np.array([[p.x, p.y, p.z] for p in w], np.float32) * FLIP,
                                  side[0].category_name[0]))
                with self.lock:
                    k = self.packet
                    self._assign(k, found, t, asp)

    @staticmethod
    def _assign(k, found, t, asp):
        """Asigna cada mano a la muñeca más cercana del cuerpo: la etiqueta de MediaPipe se confunde."""
        if not found:
            return
        if k.pose_img is not None and t - k.t_pose < 0.5:
            wr = {"L": k.pose_img[15], "R": k.pose_img[16]}
            cost = lambda f, s: np.hypot((f[0][0, 0] - wr[s][0]) * asp, f[0][0, 1] - wr[s][1])
            if len(found) == 2:
                a, b = found
                pairs = [("L", a), ("R", b)] if cost(a, "L") + cost(b, "R") <= cost(a, "R") + cost(b, "L") else [("R", a), ("L", b)]
            else:
                pairs = [("L" if cost(found[0], "L") <= cost(found[0], "R") else "R", found[0])]
        elif len(found) == 2:  # sin cuerpo: la izquierda real sale a la derecha de la imagen
            a, b = sorted(found, key=lambda f: -f[0][0, 0])
            pairs = [("L", a), ("R", b)]
        else:
            pairs = [("L" if found[0][0][0, 0] > 0.5 else "R", found[0])]
        for s, f in pairs:
            k.hands_px[s], k.hands[s], k.t_hand[s] = f[0], f[1], t

    def _face(self):
        import mediapipe as mp
        V = mp.tasks.vision
        opt = V.FaceLandmarkerOptions(base_options=self._base("face_landmarker.task"),
                                      running_mode=V.RunningMode.VIDEO, num_faces=1,
                                      output_face_blendshapes=True, output_facial_transformation_matrixes=True)
        with V.FaceLandmarker.create_from_options(opt) as det:
            for img, ms, t, asp, src in self._frames("cara"):
                r = det.detect_for_video(img, ms)
                if not r.face_blendshapes or src is not self.source:
                    continue
                R = np.array(r.facial_transformation_matrixes[0], np.float32)[:3, :3]
                u, _, vt = np.linalg.svd(R)
                with self.lock:
                    k = self.packet
                    k.blend = {c.category_name: c.score for c in r.face_blendshapes[0]}
                    k.face_R, k.t_face = u @ vt, t
                    k.face_px = np.array([[p.x, p.y] for p in r.face_landmarks[0]], np.float32)

    def _phone(self):
        """Busca un teléfono unas seis veces por segundo, solo en modo VTuber."""
        while not self.look and not self.quit:
            time.sleep(.2)
        if self.quit:
            return
        import mediapipe as mp
        V = mp.tasks.vision
        opt = V.ObjectDetectorOptions(base_options=self._base("efficientdet_lite0.tflite"), running_mode=V.RunningMode.IMAGE,
                                      score_threshold=.32, max_results=3, category_allowlist=["cell phone"])
        hits = turn = 0
        with V.ObjectDetector.create_from_options(opt) as det:
            for img, ms, t, asp, src in self._frames("teléfono"):
                if not self.look:
                    self.box, hits = None, 0
                    time.sleep(.2)
                    continue
                # El modelo mira en cuadrado: si se le da el cuadro entero, estira el teléfono y lo toma por un mando.
                turn, full, found = turn + 1, img.numpy_view(), None
                h, w = full.shape[:2]
                n = min(h, w)
                tiles = [(0, 0, n), (w - n, h - n, n)]
                for x, y, k in self._where(t, w, h) + [tiles[turn % 2]]:
                    x, y = int(min(max(0, x), w - k)), int(min(max(0, y), h - k))
                    cut = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(full[y:y + k, x:x + k]))
                    dets = det.detect(cut).detections
                    if dets:
                        q = max(dets, key=lambda d: d.categories[0].score).bounding_box
                        found = ((x + q.origin_x) / w, (y + q.origin_y) / h, q.width / w, q.height / h)
                        break
                if src is not self.source:
                    continue
                hits = min(3, hits + 1) if found else max(0, hits - 1)
                self.box = found
                if found:
                    if hits >= 2:   # dos vistas seguidas: un falso positivo suelto no cuenta
                        with self.lock:
                            self.packet.phone_side, self.packet.t_phone = self._holder(self.packet, t, asp), t
                time.sleep(.10)

    def _where(self, t, w, h):
        """Primer sitio donde buscar, como (x, y, lado): el último teléfono visto o una mano (si hay dos, se turnan)."""
        k = self.packet
        if self.box:
            x, y, bw, bh = self.box
            c, r = (x + bw / 2, y + bh / 2), .9 * max(bw * w, bh * h)
        else:
            c = [(k.hands_px[s].mean(0), np.ptp(k.hands_px[s][:, :2] * (w, h), axis=0).max() * 1.5) for s in "LR" if s in k.hands_px and t - k.t_hand[s] < .5]
            if not c and k.pose_img is not None and t - k.t_pose < .6:
                c = [(k.pose_img[i], h * .2) for i in (15, 16) if k.pose[i, 3] > .5]
            if not c:
                return []
            c, r = c[int(t * 5) % len(c)]
        n = int(min(w, h, max(120, r * 2)))
        return [(float(c[0]) * w - n / 2, float(c[1]) * h - n / 2, n)]

    def _holder(self, k, t, asp):
        """Mano real que tiene el teléfono: la más cercana."""
        c = (self.box[0] + self.box[2] / 2, self.box[1] + self.box[3] / 2)
        far = lambda p: math.hypot((p[0] - c[0]) * asp, p[1] - c[1])
        near = {s: far(k.hands_px[s].mean(0)) for s in "LR" if s in k.hands_px and t - k.t_hand[s] < .5}
        if k.pose_img is not None and t - k.t_pose < .6:
            for s, i in (("L", 15), ("R", 16)):
                if k.pose[i, 3] > .4:
                    near[s] = min(near.get(s, 9.), far(k.pose_img[i]))
        return min(near, key=near.get) if near else ("L" if c[0] > .5 else "R")

    def close(self):
        self.quit = True
        if self.source:
            self.source.close()
