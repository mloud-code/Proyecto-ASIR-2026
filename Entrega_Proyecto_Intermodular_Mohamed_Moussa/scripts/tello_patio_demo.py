import argparse
import json
import os
import re
import socket
import sys
import threading
import time
from datetime import datetime

os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

try:
    import cv2

    HAS_CV2 = True
    try:
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
    except Exception:
        pass
except ImportError:
    cv2 = None
    HAS_CV2 = False

TELLO_IP = "192.168.10.1"
CMD_PORT = 8889
STATE_PORT = 8890
VIDEO_PORT = 11111

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR) if os.path.basename(BASE_DIR).lower() == "scripts" else BASE_DIR
QUEUE_DIR = os.path.join(PROJECT_DIR, "queue")
DEMO_IMG_DIR = os.path.join(PROJECT_DIR, "reports", "patio_demo")

MIN_BATTERY_TAKEOFF = 25
MAX_TEMP_TAKEOFF = 70
WARN_TEMP_TAKEOFF = 60
UP_CM_TO_TARGET = 80


def configurar_consola_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


class SilenciadorStderrC:
    """Silencia FD 2 (mensajes C/FFmpeg como [h264 @ ...]) conservando sys.stderr de Python."""

    def __init__(self, habilitado: bool = True):
        self.habilitado = habilitado
        self._activo = False
        self._saved_fd = None
        self._devnull_fd = None
        self._orig_py_stderr = None
        self._py_stderr_dup = None

    def activar(self) -> None:
        if not self.habilitado or self._activo:
            return
        try:
            if sys.stderr is not None:
                sys.stderr.flush()
            saved_fd = os.dup(2)
            py_dup_fd = os.dup(saved_fd)
            devnull_fd = os.open(os.devnull, os.O_WRONLY)
            py_stream = os.fdopen(py_dup_fd, "w", encoding="utf-8", errors="replace")
            os.dup2(devnull_fd, 2)

            self._saved_fd = saved_fd
            self._devnull_fd = devnull_fd
            self._orig_py_stderr = sys.stderr
            self._py_stderr_dup = py_stream
            sys.stderr = py_stream
            self._activo = True
        except Exception:
            self.desactivar()

    def desactivar(self) -> None:
        if self._orig_py_stderr is not None:
            try:
                if self._py_stderr_dup is not None:
                    self._py_stderr_dup.flush()
            except Exception:
                pass
            sys.stderr = self._orig_py_stderr
            self._orig_py_stderr = None

        if self._py_stderr_dup is not None:
            try:
                self._py_stderr_dup.close()
            except Exception:
                pass
            self._py_stderr_dup = None

        if self._saved_fd is not None:
            try:
                os.dup2(self._saved_fd, 2)
            except Exception:
                pass
            try:
                os.close(self._saved_fd)
            except Exception:
                pass
            self._saved_fd = None

        if self._devnull_fd is not None:
            try:
                os.close(self._devnull_fd)
            except Exception:
                pass
            self._devnull_fd = None

        self._activo = False


def es_respuesta_ok(resp: str | None) -> bool:
    return bool(resp and resp.strip().lower() == "ok")


def _es_texto_printable(texto: str) -> bool:
    if not texto or "\ufffd" in texto:
        return False
    return all(ch.isprintable() or ch in ("\r", "\n", "\t") for ch in texto)


def _es_entero_positivo(texto: str) -> bool:
    return texto.strip().isdigit()


def _tiene_digitos(texto: str) -> bool:
    return bool(re.search(r"\d+", texto))


def extraer_temp_max(temp_raw: str | None) -> int | None:
    if not temp_raw:
        return None
    nums = [int(n) for n in re.findall(r"\d+", str(temp_raw))]
    return max(nums) if nums else None


def vaciar_buffer(sock) -> None:
    sock.setblocking(False)
    while True:
        try:
            sock.recvfrom(2048)
        except OSError:
            break


def enviar_cmd(sock, cmd: str, timeout: float = 4.0, reintentos: int = 2, validador=None) -> str | None:
    ultimo_valido = None
    for intento in range(reintentos + 1):
        vaciar_buffer(sock)
        deadline = time.monotonic() + timeout
        try:
            sock.sendto(cmd.encode("utf-8"), (TELLO_IP, CMD_PORT))
            while time.monotonic() < deadline:
                sock.settimeout(max(0.05, deadline - time.monotonic()))
                datos, addr = sock.recvfrom(1024)
                if addr[0] != TELLO_IP:
                    continue
                resp = datos.decode("utf-8", errors="replace").strip()
                if not _es_texto_printable(resp):
                    print(f"    [UDP] {cmd} -> (paquete binario descartado)")
                    continue
                print(f"    [UDP] {cmd} -> {resp}")
                ultimo_valido = resp
                if validador is None or validador(resp):
                    return resp
                # Respuesta legible pero no válida para este comando (ej. error en command): reintenta
                break
        except OSError:
            pass
        if intento < reintentos:
            time.sleep(0.35)
    if ultimo_valido is not None:
        return ultimo_valido
    print(f"    [UDP] {cmd} -> SIN RESPUESTA")
    return None


def parsear_telemetria(trama: str) -> dict:
    campos = {}
    for par in trama.split(";"):
        if ":" in par:
            k, v = par.split(":", 1)
            campos[k.strip()] = v.strip()
    return campos


def leer_telemetria_rapida(timeout_seg: float = 1.5) -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    trama = ""
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", STATE_PORT))
        sock.settimeout(0.4)
        fin = time.monotonic() + timeout_seg
        while time.monotonic() < fin:
            try:
                datos, addr = sock.recvfrom(2048)
                if addr[0] == TELLO_IP:
                    trama = datos.decode("utf-8", errors="replace").strip()
                    break
            except socket.timeout:
                continue
    except OSError:
        pass
    finally:
        sock.close()
    return trama


class CapturadorVideoPatio:
    def __init__(self, ruta_stream: str, ruta_fallback: str = "", silenciar_ffmpeg: bool = True):
        self.ruta_stream = ruta_stream
        self.ruta_fallback = ruta_fallback
        self.cap = None
        self.ultimo_frame = None
        self.frames_recibidos = 0
        self.lock = threading.Lock()
        self.activo = False
        self.hilo = None
        self._silenciador = SilenciadorStderrC(habilitado=silenciar_ffmpeg)

    def iniciar(self) -> bool:
        if not HAS_CV2:
            print("[!] OpenCV no instalado (pip install opencv-python). Se omiten capturas.")
            return False

        self._silenciador.activar()
        rutas = [self.ruta_stream]
        if self.ruta_fallback and self.ruta_fallback != self.ruta_stream:
            rutas.append(self.ruta_fallback)

        for ruta in rutas:
            cap = cv2.VideoCapture(ruta, cv2.CAP_FFMPEG)
            if cap is not None and cap.isOpened():
                self.cap = cap
                break
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

        if self.cap is None:
            self._silenciador.desactivar()
            print("[!] No se pudo abrir el stream UDP 11111 con OpenCV.")
            return False

        self.activo = True
        self.hilo = threading.Thread(target=self._bucle, daemon=True, name="tello-video")
        self.hilo.start()
        return True

    def _bucle(self) -> None:
        while self.activo and self.cap is not None:
            try:
                ok, frame = self.cap.read()
            except Exception:
                ok, frame = False, None
            if ok and frame is not None:
                with self.lock:
                    self.ultimo_frame = frame
                    self.frames_recibidos += 1
            else:
                time.sleep(0.03)

    def guardar_foto(self, ruta_salida: str, espera_seg: float = 1.5) -> bool:
        if not HAS_CV2:
            return False
        fin = time.monotonic() + espera_seg
        while time.monotonic() < fin:
            with self.lock:
                frame = None if self.ultimo_frame is None else self.ultimo_frame.copy()
            if frame is not None:
                carpeta = os.path.dirname(ruta_salida)
                if carpeta:
                    os.makedirs(carpeta, exist_ok=True)
                ok_write = bool(cv2.imwrite(ruta_salida, frame))
                return ok_write and os.path.isfile(ruta_salida) and os.path.getsize(ruta_salida) > 0
            time.sleep(0.1)
        return False

    def detener(self) -> None:
        self.activo = False
        hilo_vivo = False
        if self.hilo is not None:
            self.hilo.join(timeout=3.0)
            hilo_vivo = self.hilo.is_alive()

        if self.cap is not None:
            if not hilo_vivo:
                try:
                    self.cap.release()
                except Exception:
                    pass
            else:
                print("[!] Aviso: hilo de vídeo aún esperando cierre UDP; se omite cap.release() concurrente.")
            self.cap = None

        self._silenciador.desactivar()


def guardar_en_queue(registro: dict) -> str:
    os.makedirs(QUEUE_DIR, exist_ok=True)
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta = os.path.join(QUEUE_DIR, f"tello_patio_{sello}.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(registro, f, indent=2, ensure_ascii=False)
    print(f"[+] Sesión guardada en queue/: {ruta}")
    return ruta


def ejecutar_demo_patio(
    min_battery: int = MIN_BATTERY_TAKEOFF,
    max_temp: int = MAX_TEMP_TAKEOFF,
    silenciar_ffmpeg: bool = True,
) -> int:
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    sesion_dir = os.path.join(DEMO_IMG_DIR, f"sesion_{sello}")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", 0))

    capturador = None
    stream_activo = False
    despego_realizado = False
    aterrizaje_ok = False
    t_takeoff = None
    t_land = None
    fotos_guardadas = []
    eventos = []
    alturas_cara = []

    def registrar(paso: str, ok: bool) -> None:
        eventos.append({"paso": paso, "ok": bool(ok), "ts": datetime.now().isoformat(timespec="seconds")})

    try:
        print("[1/6] Conectando con DJI Tello (SDK 2.0)...")
        resp_sdk = enviar_cmd(sock, "command", timeout=2.5, reintentos=2, validador=es_respuesta_ok)
        sdk_ok = es_respuesta_ok(resp_sdk)
        registrar("command", sdk_ok)
        if not sdk_ok:
            print(f"[!] No se obtuvo confirmación 'ok' del SDK (respuesta: {resp_sdk!r}). Despegue cancelado.")
            return 1

        time.sleep(0.3)
        bat_raw = enviar_cmd(sock, "battery?", timeout=2.5, reintentos=2, validador=_es_entero_positivo)
        temp_raw = enviar_cmd(sock, "temp?", timeout=2.5, reintentos=2, validador=_tiene_digitos)
        telemetria_inicial = leer_telemetria_rapida(timeout_seg=1.5)
        campos_ini = parsear_telemetria(telemetria_inicial)

        # Respaldo con telemetría UDP 8890 si faltó respuesta puntual de battery? o temp?
        if (not bat_raw or not bat_raw.isdigit()) and str(campos_ini.get("bat", "")).isdigit():
            bat_raw = str(campos_ini["bat"])
        if not temp_raw:
            tl = campos_ini.get("templ")
            th = campos_ini.get("temph")
            if tl and th:
                temp_raw = f"{tl}~{th}C"
            elif th:
                temp_raw = f"{th}C"

        bat_pct = int(bat_raw) if (bat_raw and bat_raw.isdigit()) else None
        if bat_pct is None or bat_pct < min_battery:
            print(f"[!] Despegue cancelado por seguridad energética (batería: {bat_raw}% < {min_battery}%).")
            registrar("abort_bateria", False)
            return 1

        temp_max = extraer_temp_max(temp_raw)
        if temp_max is not None and temp_max >= max_temp:
            print(
                f"[!] Despegue cancelado por seguridad térmica "
                f"(temperatura: {temp_raw} >= {max_temp} °C). Dejar enfriar el dron antes de volar."
            )
            registrar("abort_temperatura", False)
            return 1
        if temp_max is not None and temp_max >= WARN_TEMP_TAKEOFF:
            print(f"[!] Aviso térmico: temperatura inicial elevada ({temp_raw}). Enfriar el dron al finalizar.")

        print("[2/6] Activando vídeo UDP 11111...")
        resp_stream = enviar_cmd(sock, "streamon", timeout=3.0, reintentos=1, validador=es_respuesta_ok)
        stream_activo = es_respuesta_ok(resp_stream)
        registrar("streamon", stream_activo)

        if stream_activo:
            ruta_udp_timeout = f"udp://0.0.0.0:{VIDEO_PORT}?fifo_size=5000000&overrun_nonfatal=1&timeout=2000000"
            ruta_udp_simple = f"udp://0.0.0.0:{VIDEO_PORT}?fifo_size=5000000&overrun_nonfatal=1"
            capturador = CapturadorVideoPatio(
                ruta_udp_timeout,
                ruta_fallback=ruta_udp_simple,
                silenciar_ffmpeg=silenciar_ffmpeg,
            )
            if capturador.iniciar():
                time.sleep(1.2)

        print("[3/6] Despegando en patio...")
        resp_takeoff = enviar_cmd(sock, "takeoff", timeout=10.0, reintentos=0)
        despego_realizado = es_respuesta_ok(resp_takeoff)
        registrar("takeoff", despego_realizado)
        if not despego_realizado:
            print(f"[!] Despegue fallido (respuesta: {resp_takeoff!r}).")
            return 1
        t_takeoff = time.monotonic()
        time.sleep(2.5)

        print(f"[4/6] Ascendiendo +{UP_CM_TO_TARGET} cm (altura objetivo ~1.50-1.70 m)...")
        resp_up = enviar_cmd(sock, f"up {UP_CM_TO_TARGET}", timeout=8.0, reintentos=0)
        registrar(f"up {UP_CM_TO_TARGET}", es_respuesta_ok(resp_up))
        time.sleep(2.0)

        print("[5/6] Rotación 360° (4 caras), lectura ToF y captura...")
        for cara in range(1, 5):
            trama_cara = leer_telemetria_rapida(timeout_seg=0.8)
            tof_cara = parsear_telemetria(trama_cara).get("tof", "N/D")
            alturas_cara.append({"cara": cara, "tof_cm": tof_cara})

            nombre_foto = os.path.join(sesion_dir, f"cara_{cara}_{(cara - 1) * 90}deg.jpg")
            foto_ok = bool(capturador is not None and capturador.guardar_foto(nombre_foto))
            if foto_ok:
                fotos_guardadas.append(nombre_foto)
                print(f"    [+] Foto cara {cara} guardada (ToF={tof_cara} cm): {nombre_foto}")
            else:
                print(f"    [-] No se pudo capturar foto en cara {cara} (ToF={tof_cara} cm).")
            registrar(f"foto_cara_{cara}", foto_ok)

            if cara < 4:
                resp_cw = enviar_cmd(sock, "cw 90", timeout=7.0, reintentos=0)
                registrar(f"cw 90 (cara {cara})", es_respuesta_ok(resp_cw))
                time.sleep(1.8)

        print("[6/6] Aterrizando y leyendo telemetría final...")
        resp_land = enviar_cmd(sock, "land", timeout=10.0, reintentos=1, validador=es_respuesta_ok)
        t_land = time.monotonic()
        aterrizaje_ok = es_respuesta_ok(resp_land)
        registrar("land", aterrizaje_ok)

        duracion_vuelo_seg = round(max(t_land - t_takeoff, 0.0), 1) if t_takeoff is not None else None

        # Lectura post-aterrizaje de batería y temperatura (con respaldo UDP 8890)
        time.sleep(0.5)
        bat_fin_raw = enviar_cmd(sock, "battery?", timeout=2.5, reintentos=2, validador=_es_entero_positivo)
        temp_fin_raw = enviar_cmd(sock, "temp?", timeout=2.5, reintentos=2, validador=_tiene_digitos)
        telemetria_final = leer_telemetria_rapida(timeout_seg=1.5)
        campos_fin = parsear_telemetria(telemetria_final)

        if (not bat_fin_raw or not bat_fin_raw.isdigit()) and str(campos_fin.get("bat", "")).isdigit():
            bat_fin_raw = str(campos_fin["bat"])
        if not temp_fin_raw:
            tl_f = campos_fin.get("templ")
            th_f = campos_fin.get("temph")
            if tl_f and th_f:
                temp_fin_raw = f"{tl_f}~{th_f}C"
            elif th_f:
                temp_fin_raw = f"{th_f}C"

        bat_fin_pct = int(bat_fin_raw) if (bat_fin_raw and bat_fin_raw.isdigit()) else None
        temp_fin_limpia = temp_fin_raw if temp_fin_raw else "N/D"
        dur_txt = f"{duracion_vuelo_seg}s" if duracion_vuelo_seg is not None else "N/D"
        bat_fin_txt = f"{bat_fin_pct}%" if bat_fin_pct is not None else "N/D"
        print(
            f"    [+] Post-vuelo: duración={dur_txt} | "
            f"batería={bat_pct}% -> {bat_fin_txt} | temp={temp_raw if temp_raw else 'N/D'} -> {temp_fin_limpia}"
        )

        frames_total = capturador.frames_recibidos if capturador is not None else 0
        registro = {
            "tipo_prueba": "demo_patio_360",
            "ip_dron": TELLO_IP,
            "duracion_vuelo_seg": duracion_vuelo_seg,
            "bateria_inicial_pct": bat_pct,
            "bateria_final_pct": bat_fin_pct,
            "temp_inicial_raw": temp_raw if temp_raw else "N/D",
            "temp_final_raw": temp_fin_limpia,
            "altura_tof_cm": campos_ini.get("tof", "N/D"),
            "alturas_por_cara": alturas_cara,
            "camara": {
                "stream_activo": stream_activo,
                "frames_recibidos": frames_total,
                "opencv_instalado": HAS_CV2,
                "vps_inferior_sdk": "no_disponible",
            },
            "telemetria_inicial": telemetria_inicial,
            "telemetria_final": telemetria_final,
            "fotos_capturadas": fotos_guardadas,
            "eventos": eventos,
        }
        guardar_en_queue(registro)
        return 0

    except KeyboardInterrupt:
        print("\n[!] Interrumpido por usuario (Ctrl+C).")
        if despego_realizado and not aterrizaje_ok:
            print("    Forzando aterrizaje de emergencia...")
            resp_em = enviar_cmd(sock, "land", timeout=8.0, reintentos=2, validador=es_respuesta_ok)
            aterrizaje_ok = es_respuesta_ok(resp_em)
            registrar("land_emergencia_ctrl_c", aterrizaje_ok)
        return 130
    finally:
        if despego_realizado and not aterrizaje_ok:
            print("[!] Aterrizaje de seguridad en cierre...")
            resp_fin = enviar_cmd(sock, "land", timeout=8.0, reintentos=2, validador=es_respuesta_ok)
            aterrizaje_ok = es_respuesta_ok(resp_fin)
            registrar("land_emergencia_finally", aterrizaje_ok)
        if stream_activo:
            enviar_cmd(sock, "streamoff", timeout=2.0, reintentos=1, validador=es_respuesta_ok)
        if capturador is not None:
            capturador.detener()
        sock.close()


def main() -> int:
    configurar_consola_utf8()
    parser = argparse.ArgumentParser(
        description="Demostración de vuelo 360° con DJI Tello, captura UDP 11111 y volcado a queue/."
    )
    parser.add_argument(
        "--mostrar-ffmpeg",
        action="store_true",
        help="Muestra los mensajes C/FFmpeg de stderr ([h264 @ ...]) sin silenciarlos.",
    )
    parser.add_argument(
        "--min-bat",
        type=int,
        default=MIN_BATTERY_TAKEOFF,
        help=f"Batería mínima (%%) para permitir despegue (defecto: {MIN_BATTERY_TAKEOFF}).",
    )
    parser.add_argument(
        "--max-temp",
        type=int,
        default=MAX_TEMP_TAKEOFF,
        help=f"Temperatura máxima (°C) que bloquea el despegue (defecto: {MAX_TEMP_TAKEOFF}).",
    )
    args = parser.parse_args()
    if not (5 <= args.min_bat <= 100):
        parser.error("--min-bat debe estar entre 5 y 100")
    if not (35 <= args.max_temp <= 95):
        parser.error("--max-temp debe estar entre 35 y 95")

    return ejecutar_demo_patio(
        min_battery=args.min_bat,
        max_temp=args.max_temp,
        silenciar_ffmpeg=not args.mostrar_ffmpeg,
    )


if __name__ == "__main__":
    raise SystemExit(main())
