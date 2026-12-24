import argparse
import hashlib
import json
import math
import os
import queue as py_queue
import random
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

try:
    from google import genai
except ImportError:
    genai = None

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    plt = None

try:
    from fpdf import FPDF
except ImportError:
    FPDF = None

try:
    import qrcode
except ImportError:
    qrcode = None

try:
    from PIL import Image
except ImportError:
    Image = None

# ---------------- Configuracion de rutas y tolerancia a fallos ----------------
BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPT_DIR = Path(__file__).resolve().parent
QUEUE_DIR = BASE_DIR / "queue"
PROCESSED_DIR = BASE_DIR / "processed"
ERROR_DIR = BASE_DIR / "queue_error"
REPORTS_DIR = BASE_DIR / "reports"
LOG_FILE = REPORTS_DIR / "procesar_cola_gemini.log"

TELLO_SSID = "TELLO-632079"
CONNECTIVITY_HOST = "generativelanguage.googleapis.com"
CONNECTIVITY_PORT = 443

# Puedes sobrescribir esta lista con GEMINI_MODELS="modelo1,modelo2".
# El primero esta confirmado en tus ejecuciones anteriores; verifica los demas
# en tu cuenta con client.models.list(). Si alguno no existe (404), se omite.
DEFAULT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
]

API_TIMEOUT_SEC = 25.0
DEFAULT_MAX_INTENTOS = 3
DEFAULT_PRESUPUESTO_SEG = 30.0
BACKOFF_CORTO_SEG = (2.0, 4.0, 6.0, 8.0)
BACKOFF_LARGO_SEG = (4.0, 8.0, 12.0, 16.0, 20.0, 20.0)

_AVISOS_EMITIDOS: set[str] = set()

# Paleta visual CastInnova (replicada del modelo de referencia PDF)
COLOR_NAVY = (0, 51, 102)       # #003366
COLOR_LOGO_BLUE = (0, 86, 137)  # #005689
COLOR_LOGO_DARK = (21, 31, 49)  # #151F31
COLOR_SUBTITLE = (80, 80, 80)   # #505050
COLOR_TABLE_BG = (240, 244, 248)  # #F0F4F8
COLOR_RED = (153, 0, 0)         # #990000
COLOR_GREEN = (0, 102, 51)      # #006633
COLOR_BORDER = (0, 0, 0)
COLOR_LIGHT_BORDER = (203, 213, 225)
COLOR_FOOTER_BG = (248, 250, 252)

# Patron estandar Code 39 (respaldo vectorial si qrcode no esta instalado)
CODE39_PATTERNS = {
    "0": "nnnwwnwnn", "1": "wnnwnnnnw", "2": "nnwwnnnnw", "3": "wnwwnnnnn",
    "4": "nnnwwnnnw", "5": "wnnwwnnnn", "6": "nnwwwnnnn", "7": "nnnwnnwnw",
    "8": "wnnwnnwnn", "9": "nnwwnnwnn", "A": "wnnnnwnnw", "B": "nnwnnwnnw",
    "C": "wnwnnwnnn", "D": "nnnnwwnnw", "E": "wnnnwwnnn", "F": "nnwnwwnnn",
    "G": "nnnnnwwnw", "H": "wnnnnwwnn", "I": "nnwnnwwnn", "J": "nnnnwwwnn",
    "K": "wnnnnnnww", "L": "nnwnnnnww", "M": "wnwnnnnwn", "N": "nnnnwnnww",
    "O": "wnnnwnnwn", "P": "nnwnwnnwn", "Q": "nnnnnnwww", "R": "wnnnnnwwn",
    "S": "nnwnnnwwn", "T": "nnnnwnwwn", "U": "wwnnnnnnw", "V": "nwwnnnnnw",
    "W": "wwwnnnnnn", "X": "nwnnwnnnw", "Y": "wwnnwnnnn", "Z": "nwwnwnnnn",
    "-": "nwnnnnwnw", ".": "wwnnnnwnn", " ": "nwwnnnwnn", "*": "nwnnwnwnn",
}


# ---------------- Utilidades de entorno y registro ----------------
def configurar_consola_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def cargar_env_local() -> None:
    """Carga variables desde .env sin sobrescribir las ya definidas en el sistema."""
    for env_path in (BASE_DIR / ".env", SCRIPT_DIR / ".env"):
        if not env_path.is_file():
            continue
        try:
            for linea in env_path.read_text(encoding="utf-8").splitlines():
                linea = linea.strip()
                if not linea or linea.startswith("#") or "=" not in linea:
                    continue
                clave, valor = linea.split("=", 1)
                clave = clave.strip()
                valor = valor.strip().strip('"').strip("'")
                if clave and clave not in os.environ:
                    os.environ[clave] = valor
        except Exception as exc:
            print(f"[WARN] No se pudo leer {env_path.name}: {exc}")


def registrar_log(mensaje: str) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linea = f"[{ts}] {mensaje}"
    print(linea)
    try:
        with LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(linea + "\n")
    except Exception as exc:
        print(f"[WARN] No se pudo escribir en el log: {exc}")


def obtener_modelos() -> list[str]:
    env_models = os.getenv("GEMINI_MODELS", "").strip()
    fuente = env_models.split(",") if env_models else DEFAULT_MODELS
    limpios: list[str] = []
    for item in fuente:
        nombre = item.strip()
        if nombre.startswith("models/"):
            nombre = nombre[len("models/"):]
        if nombre and nombre not in limpios:
            limpios.append(nombre)
    return limpios or ["gemini-3.5-flash-lite"]


def hay_internet_api(timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection(
            (CONNECTIVITY_HOST, CONNECTIVITY_PORT), timeout=timeout
        ):
            return True
    except OSError:
        return False


def mover_sin_colision(origen: Path, carpeta_destino: Path, ts_file: str) -> Path:
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    destino = carpeta_destino / origen.name
    if destino.exists():
        destino = carpeta_destino / f"{origen.stem}_{ts_file}{origen.suffix}"
    shutil.move(str(origen), str(destino))
    return destino


def calcular_sha256_corto(ruta: Path) -> str:
    try:
        h = hashlib.sha256(ruta.read_bytes()).hexdigest().upper()
        return h[:16]
    except Exception:
        return "NO-DISPONIBLE"


def generar_ref_ticket(nombre_origen: str, ahora: datetime) -> str:
    yymm = ahora.strftime("%y%m")
    digitos = re.findall(r"\d+", nombre_origen)
    sufijo = digitos[-1][-3:] if digitos else ahora.strftime("%H%M")[-3:]
    return f"TKT-{yymm}-T01-{sufijo}"


# ---------------- Normalizacion de datos del JSON ----------------
def evaluar_estado_termico(temp_max: int | None) -> str:
    if temp_max is None:
        return "sin lectura disponible"
    if temp_max >= 70:
        return "alta (enfriamiento obligatorio antes de otro vuelo)"
    if temp_max >= 60:
        return "elevada (enfriamiento preventivo recomendado antes del siguiente vuelo)"
    return "adecuada para operación en patio"


def etiqueta_termica_corta(temp_max: int | None) -> str:
    if temp_max is None:
        return "N/D"
    if temp_max >= 70:
        return "Alta - Enfriar"
    if temp_max >= 60:
        return "Elevada"
    return "Adecuada"


def _texto_o_defecto(valor, defecto: str = "N/D") -> str:
    if valor is None:
        return defecto
    txt = str(valor).strip()
    return txt if txt else defecto


def _parsear_numero_seguro(valor, permitir_porcentaje: bool = False) -> int | float | None:
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        val = float(valor)
        if math.isfinite(val):
            return int(val) if val.is_integer() else round(val, 1)
        return None
    if isinstance(valor, str):
        limpia = valor.strip()
        if permitir_porcentaje:
            limpia = limpia.rstrip("%").strip()
        if re.fullmatch(r"\d+(?:\.\d+)?", limpia):
            val = float(limpia)
            return int(val) if val.is_integer() else round(val, 1)
    return None


def _parsear_rango_temp(raw_val) -> tuple[str, int | None, int | None]:
    temp_raw = _texto_o_defecto(raw_val, "N/D")
    temp_raw = re.sub(r"(?<=\d)\s*°?\s*C$", " °C", temp_raw, flags=re.IGNORECASE)
    temp_nums = [int(n) for n in re.findall(r"\d+", temp_raw)]
    if not temp_nums:
        return "N/D", None, None
    return temp_raw, min(temp_nums), max(temp_nums)


def _calcular_duracion_eventos(eventos: list) -> int | float | None:
    ts_takeoff = None
    ts_land = None
    for ev in eventos:
        if not isinstance(ev, dict):
            continue
        paso = str(ev.get("paso", "")).strip().lower()
        ts_str = str(ev.get("ts", "")).strip()
        if not ts_str:
            continue
        try:
            dt = datetime.fromisoformat(ts_str)
        except ValueError:
            continue
        if paso == "takeoff" and ts_takeoff is None:
            ts_takeoff = dt
        elif paso == "land" or paso.startswith("land_emergencia"):
            ts_land = dt
    if ts_takeoff is not None and ts_land is not None:
        diff = (ts_land - ts_takeoff).total_seconds()
        if diff >= 0:
            val = round(diff, 1)
            return int(val) if float(val).is_integer() else val
    return None


def _formatear_duracion(seg: int | float | None) -> str:
    if seg is None:
        return "N/D"
    if float(seg).is_integer():
        return f"{int(seg)} s"
    return f"{float(seg):.1f} s"


def _formatear_delta_pct(delta: int | float | None) -> str:
    if delta is None:
        return ""
    signo = "+" if delta > 0 else ""
    if float(delta).is_integer():
        return f"{signo}{int(delta)}%"
    return f"{signo}{float(delta):.1f}%"


def _formatear_delta_temp(delta: int | None) -> str:
    if delta is None:
        return ""
    signo = "+" if delta > 0 else ""
    return f"{signo}{delta} °C"


def normalizar_datos(datos: dict, sha256_corto: str = "") -> dict:
    bateria_pct = _parsear_numero_seguro(datos.get("bateria_inicial_pct"), permitir_porcentaje=True)
    bateria_final_pct = _parsear_numero_seguro(datos.get("bateria_final_pct"), permitir_porcentaje=True)
    bateria_delta_pct = None
    if bateria_pct is not None and bateria_final_pct is not None:
        d_bat = round(float(bateria_final_pct) - float(bateria_pct), 1)
        bateria_delta_pct = int(d_bat) if d_bat.is_integer() else d_bat

    temp_raw, temp_min, temp_max = _parsear_rango_temp(datos.get("temp_inicial_raw"))
    temp_final_raw, temp_final_min, temp_final_max = _parsear_rango_temp(datos.get("temp_final_raw"))
    temp_max_candidatos = [t for t in (temp_max, temp_final_max) if t is not None]
    temp_max_global = max(temp_max_candidatos) if temp_max_candidatos else None
    temp_delta_max = (
        (temp_final_max - temp_max)
        if (temp_max is not None and temp_final_max is not None)
        else None
    )

    cam = datos.get("camara") if isinstance(datos.get("camara"), dict) else {}
    stream_activo = bool(cam.get("stream_activo", False))
    try:
        raw_frames = cam.get("frames_recibidos", 0)
        frames_recibidos = 0 if isinstance(raw_frames, bool) else int(raw_frames or 0)
    except (TypeError, ValueError):
        frames_recibidos = 0
    vps_sdk = _texto_o_defecto(cam.get("vps_inferior_sdk"), "no_disponible")

    fotos_raw = datos.get("fotos_capturadas")
    fotos_lista = [
        str(item).strip()
        for item in (fotos_raw if isinstance(fotos_raw, list) else [])
        if item is not None and str(item).strip()
    ]

    fotos_info = []
    fotos_presentes = 0
    for ruta_str in fotos_lista:
        ruta = Path(ruta_str)
        existe = ruta.is_file()
        tam_kb = round(ruta.stat().st_size / 1024, 1) if existe else 0.0
        if existe:
            fotos_presentes += 1
        fotos_info.append(
            {
                "nombre": ruta.name,
                "ruta": str(ruta),
                "existe": existe,
                "tamano_kb": tam_kb,
            }
        )

    if "opencv_instalado" in cam and cam["opencv_instalado"] is not None:
        opencv_estado = bool(cam["opencv_instalado"])
    elif frames_recibidos > 0 or len(fotos_lista) > 0:
        opencv_estado = True
    else:
        opencv_estado = "no_confirmado"

    alturas_raw = datos.get("alturas_por_cara")
    alturas = alturas_raw if isinstance(alturas_raw, list) else []
    tof_vals = []
    for item in alturas:
        if isinstance(item, dict):
            m = re.search(r"\d+", _texto_o_defecto(item.get("tof_cm"), ""))
            if m:
                tof_vals.append(int(m.group(0)))
    tof_media = round(sum(tof_vals) / len(tof_vals), 1) if tof_vals else None

    eventos_raw = datos.get("eventos")
    eventos = eventos_raw if isinstance(eventos_raw, list) else []
    eventos_fallidos = [
        _texto_o_defecto(ev.get("paso"), "desconocido")
        for ev in eventos
        if isinstance(ev, dict) and not ev.get("ok", True)
    ]

    duracion_raw = _parsear_numero_seguro(datos.get("duracion_vuelo_seg"), permitir_porcentaje=False)
    if duracion_raw is not None and duracion_raw >= 0:
        duracion_vuelo_seg = duracion_raw
    else:
        duracion_vuelo_seg = _calcular_duracion_eventos(eventos)

    telemetria_inicial = _texto_o_defecto(
        datos.get("telemetria_inicial") or datos.get("telemetria_real"), ""
    )
    telemetria_final = _texto_o_defecto(datos.get("telemetria_final"), "")

    return {
        "tipo_prueba": _texto_o_defecto(datos.get("tipo_prueba"), "demo_patio_360"),
        "ip_dron": _texto_o_defecto(datos.get("ip_dron"), "192.168.10.1"),
        "ssid_dron": TELLO_SSID,
        "duracion_vuelo_seg": duracion_vuelo_seg,
        "bateria_pct": bateria_pct,
        "bateria_final_pct": bateria_final_pct,
        "bateria_delta_pct": bateria_delta_pct,
        "temp_raw": temp_raw,
        "temp_min": temp_min,
        "temp_max": temp_max,
        "temp_final_raw": temp_final_raw,
        "temp_final_min": temp_final_min,
        "temp_final_max": temp_final_max,
        "temp_max_global": temp_max_global,
        "temp_delta_max": temp_delta_max,
        "estado_termico": evaluar_estado_termico(temp_max_global),
        "etiqueta_termica": etiqueta_termica_corta(temp_max_global),
        "altura_tof_inicial": _texto_o_defecto(datos.get("altura_tof_cm"), "N/D"),
        "alturas_por_cara": alturas,
        "tof_media": tof_media,
        "stream_activo": stream_activo,
        "frames_recibidos": frames_recibidos,
        "vps_inferior_sdk": vps_sdk,
        "opencv_estado": opencv_estado,
        "telemetria_inicial": telemetria_inicial,
        "telemetria_final": telemetria_final,
        "fotos_capturadas_count": len(fotos_lista),
        "fotos_presentes_en_disco": fotos_presentes,
        "fotos_info": fotos_info,
        "eventos_count": len(eventos),
        "eventos_fallidos": eventos_fallidos,
        "sha256_corto": sha256_corto,
    }


# ---------------- Prompt para Gemini y motor local offline ----------------
def construir_prompt(info: dict, nombre_origen: str) -> str:
    resumen_json = {
        "origen": nombre_origen,
        "tipo_prueba": info["tipo_prueba"],
        "red_wifi_ssid": info["ssid_dron"],
        "ip_dron": info["ip_dron"],
        "duracion_vuelo_seg": info["duracion_vuelo_seg"] if info["duracion_vuelo_seg"] is not None else "N/D",
        "bateria_inicial_pct": info["bateria_pct"] if info["bateria_pct"] is not None else "N/D",
        "bateria_final_pct": info["bateria_final_pct"] if info["bateria_final_pct"] is not None else "N/D",
        "variacion_bateria_pct": info["bateria_delta_pct"] if info["bateria_delta_pct"] is not None else "N/D",
        "temp_inicial_raw": info["temp_raw"],
        "temp_final_raw": info["temp_final_raw"],
        "variacion_temp_max_c": info["temp_delta_max"] if info["temp_delta_max"] is not None else "N/D",
        "evaluacion_termica": info["estado_termico"],
        "altura_tof_inicial_cm": info["altura_tof_inicial"],
        "alturas_por_cara": info["alturas_por_cara"],
        "telemetria_inicial_disponible": bool(info["telemetria_inicial"]),
        "telemetria_final_disponible": bool(info["telemetria_final"]),
        "camara": {
            "stream_activo": info["stream_activo"],
            "frames_recibidos": info["frames_recibidos"],
            "opencv_instalado": info["opencv_estado"],
            "vps_inferior_sdk": info["vps_inferior_sdk"],
        },
        "fotos_capturadas_count": info["fotos_capturadas_count"],
        "fotos_presentes_en_disco": info["fotos_presentes_en_disco"],
        "eventos_fallidos": info["eventos_fallidos"],
    }
    fence = "`" * 3
    json_bloque = json.dumps(resumen_json, ensure_ascii=False, indent=2)

    if "land" in info["eventos_fallidos"]:
        regla_land = (
            '8. Como "land" figura en eventos_fallidos, explica brevemente sus causas probables en el aterrizaje '
            "(aterrizaje automático previo por batería/temperatura o rechazo/tiempo de espera agotado en UDP) sin afirmarlo como certeza absoluta."
        )
    else:
        regla_land = (
            '8. Si eventos_fallidos está vacío o no contiene "land", indica brevemente que la secuencia '
            "finalizó sin incidencias y NO menciones causas hipotéticas de fallo en el aterrizaje."
        )

    return f"""Actúa como técnico de sistemas redactando un dictamen breve de auditoría en español (sin emojis, sin asteriscos dobles **).

Formato obligatorio de salida (usa exactamente estas dos etiquetas en líneas separadas):
[DICTAMEN]
- (3 viñetas técnicas concisas, máx. 24 palabras por viñeta, listas para maquetar en PDF A4)
[ACCIONES]
- (3 o 4 acciones preventivas breves y verificables, máx. 22 palabras por viñeta)

Reglas estrictas de veracidad:
1. Usa exclusivamente los datos del JSON inferior; no inventes métricas de ESC, corriente, MAC, SN, RTK ni temperaturas por motor.
2. Secuencia real de vuelo: inicio de modo SDK, activación de vídeo, despegue, ascenso de 80 cm, cuatro giros horarios de 90° (4 caras), aterrizaje y cierre de vídeo. No omitas el despegue antes del ascenso.
3. No confundas el SSID ({info["ssid_dron"]}) con la IP ({info["ip_dron"]}).
4. Mantén coherencia térmica: evalúa tanto la temperatura inicial como la final; si alguna máxima es >= 60 °C, descríbela como elevada/alta (no nominal) y recomienda enfriamiento.
5. Menciona que el sensor VPS inferior no está expuesto por el SDK oficial.
6. Si frames_recibidos es 0 y fotos_capturadas_count es 0, no atribuyas el fallo a la cámara ni a la faja física antes de verificar OpenCV y UDP 11111.
7. Si fotos_capturadas_count > 0, indica cuántos fotogramas llegaron, que las fotos están verificadas en disco y recomienda inspección visual de las fotos guardadas frente a posibles artefactos por pérdidas H.264/UDP (nunca "inspección visual del enlace UDP").
{regla_land}
9. Escribe en español técnico correcto CON todas las tildes (conexión, batería, evaluación, térmica, sesión, máxima, recepción, vídeo, pérdidas, Wi-Fi, duración). Usa cifras y símbolos (ej.: 87%, 59~62 °C, 34 s) en lugar de palabras, y evita frases literales del JSON como "eventos fallidos vacíos".
10. Redacta íntegramente en español técnico: describe las fases del vuelo en español (inicio de modo SDK, activación de vídeo, despegue, ascenso de 80 cm, giros horarios de 90°, aterrizaje y cierre de vídeo) y usa "fotogramas" en lugar de "frames", "flujo de vídeo" en lugar de "stream" y "tiempo de espera agotado" en lugar de "timeout". Conserva solo siglas técnicas estándar (Wi-Fi, SSID, IP, UDP, SDK, ToF, VPS, H.264, ESC).
11. Al recomendar verificación de batería, no exijas el porcentaje exacto de la sesión (ej.: 80%); indica el umbral recomendado (>= 60%) o el mínimo de seguridad (>= 25%).
12. Si bateria_final_pct, temp_final_raw o duracion_vuelo_seg son distintos de "N/D", integra el consumo de batería, la evolución térmica al aterrizar y la duración del vuelo en el dictamen; si son "N/D", no los inventes.

JSON de la sesión:
{fence}json
{json_bloque}
{fence}
"""


def generar_secciones_locales(info: dict, motivo_fallo: str = "") -> tuple[list[str], list[str]]:
    bateria_ini_txt = f"{info['bateria_pct']}%" if info["bateria_pct"] is not None else "N/D"
    if info["bateria_final_pct"] is not None:
        delta_b = _formatear_delta_pct(info["bateria_delta_pct"])
        bateria_desc = f"{bateria_ini_txt} -> {info['bateria_final_pct']}%" + (f" ({delta_b})" if delta_b else "")
    else:
        bateria_desc = f"{bateria_ini_txt} (inicial)"

    if info["temp_final_raw"] != "N/D":
        delta_t = _formatear_delta_temp(info["temp_delta_max"])
        temp_desc = f"{info['temp_raw']} -> {info['temp_final_raw']}" + (f" ({delta_t} máx.)" if delta_t else "")
    else:
        temp_desc = f"{info['temp_raw']} (inicial)"

    tof_media_txt = f"{info['tof_media']} cm" if info["tof_media"] is not None else "N/D"
    dur_txt = _formatear_duracion(info["duracion_vuelo_seg"])
    dur_frag = f" Duración de vuelo: {dur_txt}." if info["duracion_vuelo_seg"] is not None else ""

    flujo_txt = "sí" if info["stream_activo"] else "no"
    mapa_eventos_es = {
        "command": "inicio de modo SDK",
        "streamon": "activación de vídeo",
        "takeoff": "despegue",
        "up 80": "ascenso de 80 cm",
        "land": "aterrizaje",
        "streamoff": "cierre de vídeo",
    }

    dictamen = [
        (
            f"Balance energético y térmico: batería {bateria_desc} y temperatura {temp_desc} "
            f"- {info['estado_termico']}. Sin datos de ESC ni corriente (límite SDK)."
        ),
        (
            f"Cámara UDP 11111: flujo de vídeo activo ({flujo_txt}), {info['frames_recibidos']} fotogramas recibidos "
            f"y {info['fotos_presentes_en_disco']}/{info['fotos_capturadas_count']} fotos verificadas en disco. "
            "Sensor VPS inferior no expuesto por el SDK oficial."
        ),
    ]
    if info["eventos_fallidos"]:
        fallos_es = ", ".join(mapa_eventos_es.get(ev.lower(), ev) for ev in info["eventos_fallidos"])
        extra = (
            " En el aterrizaje, evaluar posible aterrizaje automático previo o tiempo de espera agotado en UDP."
            if "land" in info["eventos_fallidos"]
            else ""
        )
        dictamen.append(
            f"Incidencias registradas en la secuencia: {fallos_es}.{extra}{dur_frag} Altura ToF media: {tof_media_txt}."
        )
    else:
        dictamen.append(
            "Secuencia completa sin incidencias (inicio de modo SDK, activación de vídeo, despegue, ascenso de 80 cm, 4 giros horarios de 90°, aterrizaje y cierre de vídeo)."
            f"{dur_frag} Altura ToF media: {tof_media_txt}."
        )

    acciones = []
    temp_ref_str = info["temp_final_raw"] if info["temp_final_raw"] != "N/D" else info["temp_raw"]
    if info["temp_max_global"] is not None and info["temp_max_global"] >= 60:
        acciones.append(
            f"Dejar enfriar el equipo hasta bajar de 55 °C antes del próximo vuelo (registrada: {temp_ref_str})."
        )
    bat_ref = info["bateria_final_pct"] if info["bateria_final_pct"] is not None else info["bateria_pct"]
    if bat_ref is not None and bat_ref < 60:
        acciones.append(
            f"Cargar la batería por encima del 60% antes de una nueva prueba (restante: {bat_ref}%)."
        )
    if info["stream_activo"] and info["frames_recibidos"] == 0 and info["fotos_capturadas_count"] == 0:
        acciones.append(
            "Verificar instalación de OpenCV y recepción UDP 11111 antes de sospechar del hardware de cámara."
        )
    elif info["fotos_capturadas_count"] > 0:
        acciones.append(
            "Inspeccionar visualmente las imágenes guardadas para descartar bloques o bandas dañadas por pérdidas H.264/UDP."
        )
    if "land" in info["eventos_fallidos"]:
        acciones.append(
            "Revisar logs y enlace Wi-Fi durante 'land' para diferenciar aterrizaje automático de timeout UDP."
        )
    if info["altura_tof_inicial"] == "N/D" or not info["telemetria_inicial"]:
        acciones.append(
            "Comprobar la llegada inicial de telemetría por UDP 8890 antes de ejecutar takeoff."
        )
    if not acciones:
        acciones.append(
            f"Mantener comprobación previa del enlace Wi-Fi {info['ssid_dron']} (IP {info['ip_dron']}) y batería superior al 60%."
        )
    if motivo_fallo and len(acciones) < 4:
        acciones.append(
            "Reprocesar el archivo pendiente en queue/ cuando vuelva el acceso a Gemini API."
        )

    return dictamen[:3], acciones[:4]


_TILDES_ES = {
    "conexion": "conexión",
    "bateria": "batería",
    "evaluacion": "evaluación",
    "termica": "térmica",
    "termico": "térmico",
    "sesion": "sesión",
    "vacios": "vacíos",
    "vacio": "vacío",
    "finalizo": "finalizó",
    "maxima": "máxima",
    "maximo": "máximo",
    "minima": "mínima",
    "minimo": "mínimo",
    "recepcion": "recepción",
    "perdidas": "pérdidas",
    "perdida": "pérdida",
    "telemetria": "telemetría",
    "camara": "cámara",
    "rotacion": "rotación",
    "imagenes": "imágenes",
    "pagina": "página",
    "diagnostico": "diagnóstico",
    "auditoria": "auditoría",
    "tecnico": "técnico",
    "tecnica": "técnica",
    "automatico": "automático",
    "automatica": "automática",
    "informacion": "información",
    "configuracion": "configuración",
    "inspeccion": "inspección",
    "verificacion": "verificación",
    "intervencion": "intervención",
    "energia": "energía",
    "energetico": "energético",
    "energetica": "energética",
    "video": "vídeo",
    "duracion": "duración",
    "variacion": "variación",
    "wifi": "Wi-Fi",
}

_PATRON_TILDES_ES = re.compile(
    r"(?<![A-Za-z0-9_./=-])(" + "|".join(sorted(_TILDES_ES.keys(), key=len, reverse=True)) + r")(?![A-Za-z0-9_/=-]|\.[A-Za-z0-9])",
    flags=re.IGNORECASE,
)


def _normalizar_ortografia_es(texto: str) -> str:
    """Corrige tildes frecuentes omitidas por el modelo sin tocar identificadores ni rutas."""
    def _reemplazar(match: re.Match) -> str:
        orig = match.group(0)
        key = orig.lower()
        reempl = _TILDES_ES.get(key, orig)
        if key == "wifi":
            return reempl
        if orig.isupper():
            return reempl.upper()
        if orig[0].isupper():
            return reempl[0].upper() + reempl[1:]
        return reempl

    t = _PATRON_TILDES_ES.sub(_reemplazar, texto)
    t = re.sub(r"\b(\d+)\s+por\s+ciento\b", r"\1%", t, flags=re.IGNORECASE)
    t = re.sub(
        r"\b(\d+)\s+a\s+(\d+)\s+grados\s+(?:cent[ií]grados|celsius)\b",
        r"\1~\2 °C",
        t,
        flags=re.IGNORECASE,
    )
    t = re.sub(
        r"\b(\d+(?:~\d+)?)\s+grados\s+(?:cent[ií]grados|celsius)\b",
        r"\1 °C",
        t,
        flags=re.IGNORECASE,
    )
    t = re.sub(r"\b(temperatura)\s+t[eé]rmica\b", r"\1", t, flags=re.IGNORECASE)
    t = re.sub(r"\bH\.264\s+o\s+UDP\b", "H.264/UDP", t, flags=re.IGNORECASE)
    t = re.sub(r"\bframes\b", "fotogramas", t, flags=re.IGNORECASE)
    t = re.sub(r"\btimeout\b", "tiempo de espera agotado", t, flags=re.IGNORECASE)
    return t


def _limpiar_linea_md(texto: str) -> str:
    t = texto.strip()
    t = re.sub(r"^[\-\*\u2022]+\s*", "", t)
    t = re.sub(r"^\d+[\.\)]\s*", "", t)
    t = t.replace("**", "").replace("__", "").replace("`", "")
    t = re.sub(r"\s+", " ", t).strip()
    return _normalizar_ortografia_es(t)


def parsear_secciones_ia(texto_ia: str, info: dict) -> tuple[list[str], list[str]]:
    dictamen: list[str] = []
    acciones: list[str] = []
    seccion_actual = None

    for raw in texto_ia.splitlines():
        linea = raw.strip()
        if not linea:
            continue
        upper = linea.upper()
        if "[DICTAMEN]" in upper or ("DICTAMEN" in upper and linea.startswith("#")):
            seccion_actual = "dictamen"
            continue
        if "[ACCIONES]" in upper or (("ACCIONES" in upper or "PROTOCOLO" in upper) and linea.startswith("#")):
            seccion_actual = "acciones"
            continue
        if linea.startswith("#") or linea == "---":
            continue
        if seccion_actual == "dictamen":
            limpia = _limpiar_linea_md(linea)
            if limpia:
                dictamen.append(limpia)
        elif seccion_actual == "acciones":
            limpia = _limpiar_linea_md(linea)
            if limpia:
                acciones.append(limpia)

    if not dictamen and not acciones:
        candidatos = [
            _limpiar_linea_md(l)
            for l in texto_ia.splitlines()
            if l.strip().startswith(("-", "*", "1.", "2.", "3.", "4."))
        ]
        dictamen = candidatos[:3]
        acciones = candidatos[3:7]

    loc_dict, loc_acc = generar_secciones_locales(info)
    if not dictamen:
        dictamen = loc_dict
    if not acciones:
        acciones = loc_acc
    return dictamen[:4], acciones[:4]


def construir_markdown_informe(
    info: dict,
    nombre_origen: str,
    ref_ticket: str,
    ts_iso: str,
    modelo_usado: str,
    dictamen: list[str],
    acciones: list[str],
    es_fallback: bool,
    motivo_fallo: str = "",
    modo_origen: str = "",
) -> str:
    bateria_ini_txt = f"{info['bateria_pct']}%" if info["bateria_pct"] is not None else "N/D"
    if info["bateria_final_pct"] is not None:
        delta_b = _formatear_delta_pct(info["bateria_delta_pct"])
        bateria_txt = f"{bateria_ini_txt} -> {info['bateria_final_pct']}%" + (f" ({delta_b})" if delta_b else "")
    else:
        bateria_txt = bateria_ini_txt

    if info["temp_final_raw"] != "N/D":
        delta_t = _formatear_delta_temp(info["temp_delta_max"])
        temp_md_txt = f"{info['temp_raw']} -> {info['temp_final_raw']}" + (f" ({delta_t} máx.)" if delta_t else "")
    else:
        temp_md_txt = info["temp_raw"]
    duracion_md_txt = _formatear_duracion(info["duracion_vuelo_seg"])
    lineas_alturas = "\n".join(
        f"  - Cara {a.get('cara', '?')}: {a.get('tof_cm', 'N/D')} cm"
        for a in info["alturas_por_cara"]
        if isinstance(a, dict)
    ) or "  - Sin lecturas ToF registradas."

    lineas_fotos = "\n".join(
        f"  - `{f['nombre']}`: {'OK' if f['existe'] else 'NO ENCONTRADO'} ({f['tamano_kb']} KB)"
        for f in info["fotos_info"]
    ) or "  - Ninguna foto registrada en esta sesión."

    fallos_txt = ", ".join(info["eventos_fallidos"]) if info["eventos_fallidos"] else "ninguno"
    dict_md = "\n".join(f"- {x}" for x in dictamen)
    acc_md = "\n".join(f"{i}. {x}" for i, x in enumerate(acciones, start=1))

    modo = modo_origen or ("contingencia" if es_fallback else "ia")
    if modo == "resumen_local":
        titulo = f"# Resumen Local ({modelo_usado})"
        modo_linea = "- Modo: Resumen local determinista (sin llamada API)"
    elif modo == "contingencia":
        titulo = f"# Diagnóstico en Contingencia Local ({modelo_usado})"
        modo_linea = (
            f"- Estado en cola: pendiente en `queue/` para reprocesar con Gemini API\n"
            f"- Motivo del modo local: `{motivo_fallo}`"
        )
    else:
        titulo = f"# Diagnóstico Gemini ({modelo_usado})"
        api_tier = os.getenv("GEMINI_API_TIER", "Nivel gratuito").strip() or "Nivel gratuito"
        modo_linea = f"- Modo: API en la nube (Gemini API - {api_tier})"

    return f"""{titulo}

- Referencia: `{ref_ticket}`
- Origen: `{nombre_origen}`
- Fecha: `{ts_iso}`
- Técnico ASIR: Mohamed Moussa (2 ASIR B)
- Centro: IES Virgen del Carmen (Jaén) | Taller CastInnova (CADE Jaén)
{modo_linea}

## 1. Telemetría de Sesión

- **Red Wi-Fi Tello (SSID):** `{info['ssid_dron']}` (IP `{info['ip_dron']}`)
- **Duración del vuelo (`takeoff` -> `land`):** {duracion_md_txt}
- **Batería (inicial -> aterrizaje):** {bateria_txt}
- **Temperatura (inicial -> aterrizaje):** {temp_md_txt} ({info['estado_termico']})
- **Altura ToF inicial:** {info['altura_tof_inicial']} cm (previa a `takeoff` y `up 80`)
- **Alturas por cara (ToF):**
{lineas_alturas}
- **Cámara (UDP 11111):** `stream_activo={info['stream_activo']}`, `frames_recibidos={info['frames_recibidos']}`, `opencv_instalado={info['opencv_estado']}`, `vps_inferior_sdk={info['vps_inferior_sdk']}`
- **Eventos con error (`ok: false`):** {fallos_txt}

## 2. Dictamen Técnico

{dict_md}

## 3. Protocolo de Intervención y Acciones Preventivas

{acc_md}

## 4. Evidencias Verificadas en Disco ({info['fotos_presentes_en_disco']}/{info['fotos_capturadas_count']})

{lineas_fotos}
"""


# ---------------- Generacion PDF (replica visual CastInnova) ----------------
def _pdf_safe(texto: str) -> str:
    reemplazos = {
        "\u2014": "-", "\u2013": "-", "\u2212": "-",
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2022": "-", "\u2192": "->", "\u2265": ">=", "\u2264": "<=",
        "\u2026": "...", "\u00a0": " ",
    }
    t = str(texto)
    for k, v in reemplazos.items():
        t = t.replace(k, v)
    return t.encode("latin-1", "replace").decode("latin-1")


def _buscar_logo_castinnova() -> Path | None:
    candidatos = [
        BASE_DIR / "docs_img" / "logo_castinnova.png",
        SCRIPT_DIR / "docs_img" / "logo_castinnova.png",
        BASE_DIR.parent / "docs_img" / "logo_castinnova.png",
        BASE_DIR / "docs_img" / "logo.png",
        BASE_DIR / "assets" / "logo_castinnova.png",
        BASE_DIR / "assets" / "logo.png",
        BASE_DIR / "logo_castinnova.png",
        BASE_DIR / "logo.png",
        SCRIPT_DIR / "assets" / "logo_castinnova.png",
        SCRIPT_DIR / "logo_castinnova.png",
        SCRIPT_DIR / "logo.png",
    ]
    for c in candidatos:
        if c.is_file():
            return c
    return None


def _generar_grafica_dual(info: dict, salida_png: Path) -> bool:
    """Genera 3 subgráficos con ejes independientes: ToF (cm), Batería (%) y Temperatura (°C)."""
    if plt is None:
        return False

    tiene_bat_fin = info["bateria_final_pct"] is not None
    tiene_tmp_fin = info["temp_final_max"] is not None
    ratios = [1.55, 0.92 if tiene_bat_fin else 0.72, 1.08]

    fig, (ax_tof, ax_bat, ax_tmp) = plt.subplots(
        1,
        3,
        figsize=(10.0, 3.0),
        dpi=200,
        gridspec_kw={"width_ratios": ratios},
    )
    fig.patch.set_facecolor("white")
    label_bbox = dict(facecolor="white", edgecolor="none", pad=0.65, alpha=1.0)

    # ---- Panel 1: Alturas ToF por cara (cm) ----
    etiquetas_tof = []
    valores_tof = []
    angulos = {1: "0°", 2: "90°", 3: "180°", 4: "270°"}
    for idx, item in enumerate(info["alturas_por_cara"], start=1):
        if isinstance(item, dict):
            cara = item.get("cara", idx)
            m = re.search(r"\d+", str(item.get("tof_cm", "")))
            if m:
                ang = angulos.get(cara, "")
                etiquetas_tof.append(f"Cara {cara}\n({ang})" if ang else f"Cara {cara}")
                valores_tof.append(int(m.group(0)))

    dur_lbl = f" | {_formatear_duracion(info['duracion_vuelo_seg'])}" if info["duracion_vuelo_seg"] is not None else ""
    ax_tof.set_title(f"Alturas ToF 360° (cm){dur_lbl}", fontsize=9.0, fontweight="bold", color="#003366", pad=7)
    ax_tof.grid(True, linestyle="--", alpha=0.55, color="#B0BEC5")
    if valores_tof:
        xs = list(range(len(valores_tof)))
        media = sum(valores_tof) / len(valores_tof)
        ax_tof.plot(xs, valores_tof, color="#003366", linewidth=2.3, marker="o", markersize=6.0, label="ToF (cm)")
        ax_tof.axhline(media, color="#2E8B6E", linestyle="--", linewidth=1.3, label=f"Media ({media:.1f} cm)")
        for x, y in zip(xs, valores_tof):
            offset_y = -13 if y < media else 8
            ax_tof.annotate(
                f"{y} cm",
                (x, y),
                textcoords="offset points",
                xytext=(0, offset_y),
                ha="center",
                fontsize=7.2,
                color="#003366",
                fontweight="bold",
            )
        ymin = max(0, min(valores_tof) - 26)
        ymax = max(valores_tof) + 28
        ax_tof.set_ylim(ymin, ymax)
        ax_tof.set_xlim(-0.38, len(xs) - 0.62)
        ax_tof.set_xticks(xs)
        ax_tof.set_xticklabels(etiquetas_tof, fontsize=7.5)
        ax_tof.legend(loc="lower left", fontsize=6.9, frameon=True, facecolor="white", edgecolor="#CBD5E1")
    else:
        ax_tof.text(
            0.5,
            0.5,
            "Sin lecturas ToF\npor cara en esta sesión",
            ha="center",
            va="center",
            fontsize=8.2,
            color="#64748B",
            transform=ax_tof.transAxes,
        )
        ax_tof.set_ylim(0, 200)
        ax_tof.set_xticks([])
    ax_tof.set_ylabel("Altura ToF (cm)", fontsize=7.9, color="#222222")

    # ---- Panel 2: Batería (%) Inicial vs Final ----
    b_vals: list[float] = []
    b_labels: list[str] = []
    if info["bateria_pct"] is not None:
        b_vals.append(float(info["bateria_pct"]))
        b_labels.append("Inicial" if tiene_bat_fin else "Carga")
    if tiene_bat_fin:
        b_vals.append(float(info["bateria_final_pct"]))
        b_labels.append("Aterrizaje")

    delta_b_lbl = _formatear_delta_pct(info["bateria_delta_pct"])
    titulo_bat = f"Batería (%) [{delta_b_lbl}]" if (tiene_bat_fin and delta_b_lbl) else (
        "Batería (%)" if tiene_bat_fin else "Batería Inicial (%)"
    )
    ax_bat.set_title(titulo_bat, fontsize=9.0, fontweight="bold", color="#0A6E4E", pad=7)
    ax_bat.grid(True, axis="y", linestyle="--", alpha=0.55, color="#B0BEC5")
    ax_bat.set_ylim(0, 116)
    ax_bat.axhline(25, color="#B91C1C", linestyle="--", linewidth=1.2, zorder=2, label="Mín. seg. (25%)")
    if b_vals:
        bx = list(range(len(b_vals)))
        b_colors = [
            "#0A9361" if v >= 60 else ("#D97E0A" if v >= 30 else "#D62828")
            for v in b_vals
        ]
        bars_b = ax_bat.bar(bx, b_vals, color=b_colors, width=0.48, zorder=3, edgecolor="none")
        for bar, val in zip(bars_b, b_vals):
            txt_b = f"{int(val)}%" if val.is_integer() else f"{val:.1f}%"
            ax_bat.text(
                bar.get_x() + bar.get_width() / 2,
                val + 2.8,
                txt_b,
                ha="center",
                va="bottom",
                fontsize=7.8,
                fontweight="bold",
                color="#1E293B",
                zorder=5,
                bbox=label_bbox,
            )
        ax_bat.set_xlim(-0.55, len(b_vals) - 0.45)
        ax_bat.set_xticks(bx)
        ax_bat.set_xticklabels(b_labels, fontsize=7.4)
    else:
        ax_bat.text(
            0.5,
            0.5,
            "Sin lectura\nde batería",
            ha="center",
            va="center",
            fontsize=7.8,
            color="#64748B",
            transform=ax_bat.transAxes,
        )
        ax_bat.set_xticks([])
    ax_bat.set_ylabel("Carga (%)", fontsize=7.9, color="#222222")
    ax_bat.legend(loc="upper center", fontsize=6.4, frameon=True, facecolor="white", edgecolor="#CBD5E1")

    # ---- Panel 3: Temperatura (°C) Inicial vs Final ----
    t_labels: list[str] = []
    t_vals: list[float] = []
    t_colors: list[str] = []
    if tiene_tmp_fin and info["temp_max"] is not None:
        r_ini = info["temp_raw"].replace(" °C", "")
        r_fin = info["temp_final_raw"].replace(" °C", "")
        t_labels = [f"Inicial\n({r_ini})", f"Aterrizaje\n({r_fin})"]
        t_vals = [float(info["temp_max"]), float(info["temp_final_max"])]
    elif info["temp_min"] is not None and info["temp_max"] is not None:
        if info["temp_min"] != info["temp_max"]:
            t_labels = ["Temp Mín", "Temp Máx"]
            t_vals = [float(info["temp_min"]), float(info["temp_max"])]
        else:
            t_labels = ["Temperatura"]
            t_vals = [float(info["temp_max"])]
    elif tiene_tmp_fin:
        t_labels = ["Aterrizaje"]
        t_vals = [float(info["temp_final_max"])]

    t_colors = [
        "#0A9361" if v < 60 else ("#D97E0A" if v < 70 else "#D62828")
        for v in t_vals
    ]

    delta_t_lbl = _formatear_delta_temp(info["temp_delta_max"])
    titulo_tmp = f"Temperatura Máx. (°C) [{delta_t_lbl}]" if (tiene_tmp_fin and delta_t_lbl) else (
        "Temperatura (°C)" if tiene_tmp_fin else "Temperatura Inicial (°C)"
    )
    ax_tmp.set_title(titulo_tmp, fontsize=8.8, fontweight="bold", color="#8B0000", pad=7)
    ax_tmp.grid(True, axis="y", linestyle="--", alpha=0.55, color="#B0BEC5")
    top_tmp = max([96.0] + [v + 20.0 for v in t_vals])
    ax_tmp.set_ylim(0, top_tmp)
    ax_tmp.axhline(70, color="#111111", linestyle=":", linewidth=1.35, zorder=2, label="Máx. seguro (70 °C)")
    if t_vals:
        tx = list(range(len(t_vals)))
        bars_t = ax_tmp.bar(tx, t_vals, color=t_colors, width=0.50, zorder=3, edgecolor="none")
        for bar, val in zip(bars_t, t_vals):
            txt_t = f"{int(val)} °C" if val.is_integer() else f"{val:.1f} °C"
            ax_tmp.text(
                bar.get_x() + bar.get_width() / 2,
                val + 2.2,
                txt_t,
                ha="center",
                va="bottom",
                fontsize=7.6,
                fontweight="bold",
                color="#1E293B",
                zorder=5,
                bbox=label_bbox,
            )
        ax_tmp.set_xlim(-0.55, len(t_vals) - 0.45)
        ax_tmp.set_xticks(tx)
        ax_tmp.set_xticklabels(t_labels, fontsize=7.2)
    else:
        ax_tmp.text(
            0.5,
            0.5,
            "Sin lectura\nde temperatura",
            ha="center",
            va="center",
            fontsize=7.8,
            color="#64748B",
            transform=ax_tmp.transAxes,
        )
        ax_tmp.set_xticks([])
    ax_tmp.set_ylabel("Temp (°C)", fontsize=7.9, color="#222222")
    ax_tmp.legend(loc="upper center", fontsize=6.4, frameon=True, facecolor="white", edgecolor="#CBD5E1")

    for ax in (ax_tof, ax_bat, ax_tmp):
        ax.tick_params(axis="y", labelsize=7.2)
        for spine in ("top", "right", "left", "bottom"):
            ax.spines[spine].set_color("#334155")
            ax.spines[spine].set_linewidth(0.7)

    plt.tight_layout(pad=0.95, w_pad=1.5)
    fig.savefig(str(salida_png), dpi=200, facecolor="white")
    plt.close(fig)
    return salida_png.is_file()

def _generar_qr_png(payload: str, salida_png: Path) -> bool:
    if qrcode is None:
        return False
    try:
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#000000", back_color="#FFFFFF")
        img.save(str(salida_png))
        return salida_png.is_file()
    except Exception:
        return False


def _dibujar_code39(pdf, codigo: str, x: float, y: float, w: float, h: float) -> None:
    """Dibuja un codigo de barras Code 39 vectorial valido sin dependencias externas."""
    texto = "".join(ch for ch in codigo.upper() if ch in CODE39_PATTERNS and ch != "*")
    if not texto:
        texto = "TKT-TELLO"
    completo = f"*{texto}*"
    ratio = 2.4
    unidades = 0.0
    for idx, ch in enumerate(completo):
        pat = CODE39_PATTERNS[ch]
        unidades += sum(ratio if c == "w" else 1.0 for c in pat)
        if idx < len(completo) - 1:
            unidades += 1.0  # espacio estrecho entre caracteres
    u = w / max(unidades, 1.0)
    cx = x
    pdf.set_fill_color(0, 0, 0)
    for idx, ch in enumerate(completo):
        pat = CODE39_PATTERNS[ch]
        for pos, elem in enumerate(pat):
            ew = (ratio if elem == "w" else 1.0) * u
            if pos % 2 == 0:  # barra negra
                pdf.rect(cx, y, ew, h, style="F")
            cx += ew
        if idx < len(completo) - 1:
            cx += u


def _dibujar_logo_vectorial(pdf, x: float, y: float) -> None:
    """Dibuja una insignia CastInnova limpia si no se encuentra un archivo logo.png."""
    pdf.set_fill_color(*COLOR_LOGO_DARK)
    pdf.rect(x, y, 22.0, 9.0, style="F")
    pdf.set_fill_color(*COLOR_LOGO_BLUE)
    pdf.rect(x, y, 2.2, 9.0, style="F")
    pdf.set_xy(x + 2.8, y + 1.4)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 6.8)
    pdf.cell(18.5, 3.2, "CAST", ln=0, align="L")
    pdf.set_xy(x + 2.8, y + 4.5)
    pdf.set_text_color(125, 211, 252)
    pdf.set_font("Helvetica", "B", 5.8)
    pdf.cell(18.5, 3.0, "INNOVA", ln=0, align="L")
    pdf.set_text_color(0, 0, 0)


def _preparar_miniatura(ruta_foto: Path, destino_jpg: Path) -> Path | None:
    if not ruta_foto.is_file():
        return None
    if Image is None:
        return ruta_foto
    try:
        with Image.open(ruta_foto) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((640, 360))
            rgb.save(str(destino_jpg), format="JPEG", quality=82)
        return destino_jpg
    except Exception:
        return ruta_foto


def _envolver_texto_pdf(pdf, texto: str, ancho_mm: float) -> list[str]:
    """Envuelve texto segun el ancho real en mm de la fuente activa (sin perder contenido)."""
    palabras = _pdf_safe(texto).split()
    if not palabras:
        return []
    lineas: list[str] = []
    actual = ""
    for palabra in palabras:
        candidato = palabra if not actual else f"{actual} {palabra}"
        if pdf.get_string_width(candidato) <= ancho_mm:
            actual = candidato
            continue
        if actual:
            lineas.append(actual)
            actual = ""
        if pdf.get_string_width(palabra) <= ancho_mm:
            actual = palabra
        else:
            # Parte tokens largos sin espacios (ej. nombres de archivo o rutas)
            trozo = ""
            for ch in palabra:
                if trozo and pdf.get_string_width(trozo + ch) > ancho_mm:
                    lineas.append(trozo)
                    trozo = ch
                else:
                    trozo += ch
            actual = trozo
    if actual:
        lineas.append(actual)
    return lineas


def _ancho_texto_celda(pdf, x_texto: float = 13.2, limite_derecho: float = 200.0) -> float:
    """Calcula el ancho útil interior de la celda descontando c_margin para no rebasar el margen."""
    c_margin = float(getattr(pdf, "c_margin", 1.0))
    return max((limite_derecho - x_texto) - (2.0 * c_margin) - 0.6, 40.0)


def _preparar_vinetas(pdf, items: list[str], x_texto: float = 13.2) -> list[list[str]]:
    """Convierte cada viñeta en sus líneas exactas con sangría francesa dentro del margen derecho."""
    ancho_util = _ancho_texto_celda(pdf, x_texto=x_texto)
    return [_envolver_texto_pdf(pdf, it, ancho_util) for it in items if str(it).strip()]


def _altura_vinetas(vinetas_env: list[list[str]], line_h: float, gap_item: float) -> float:
    if not vinetas_env:
        return 0.0
    total = sum(max(len(ls), 1) * line_h for ls in vinetas_env)
    total += max(len(vinetas_env) - 1, 0) * gap_item
    return total


def _recortar_lineas_con_elipsis(pdf, lineas: list[str], max_lineas: int, ancho_mm: float) -> tuple[list[str], bool]:
    if len(lineas) <= max_lineas:
        return lineas, False
    if max_lineas <= 0:
        return ["..."], True
    recorte = list(lineas[:max_lineas])
    ultima = recorte[-1].rstrip()
    while len(ultima) > 3 and pdf.get_string_width(ultima + "...") > ancho_mm:
        ultima = ultima[:-1].rstrip()
    recorte[-1] = (ultima + "...") if ultima else "..."
    return recorte, True


def _escribir_vinetas_envueltas(
    pdf,
    vinetas_env: list[list[str]],
    y_inicio: float,
    line_h: float,
    gap_item: float,
    font_size: float,
    x_bullet: float = 11.0,
    x_texto: float = 13.2,
    max_lineas_por_vineta: list[int] | None = None,
) -> tuple[float, int]:
    """Dibuja todas las viñetas con sangría francesa sin omitir ninguna ni rebasar x=200 mm."""
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", font_size)
    ancho_celda = 200.0 - x_texto
    ancho_util = _ancho_texto_celda(pdf, x_texto=x_texto)
    y = y_inicio
    truncadas = 0
    ultimo_idx = len(vinetas_env) - 1
    for idx, lineas in enumerate(vinetas_env):
        if max_lineas_por_vineta is not None and idx < len(max_lineas_por_vineta):
            lineas_out, hubo_recorte = _recortar_lineas_con_elipsis(
                pdf, lineas, max_lineas_por_vineta[idx], ancho_util
            )
            if hubo_recorte:
                truncadas += 1
        else:
            lineas_out = lineas
        for l_idx, linea in enumerate(lineas_out):
            if l_idx == 0:
                pdf.set_xy(x_bullet, y)
                pdf.cell(x_texto - x_bullet, line_h, "-", border=0, ln=0, align="L")
            pdf.set_xy(x_texto, y)
            pdf.cell(ancho_celda, line_h, linea, border=0, ln=0, align="L")
            y += line_h
        if idx < ultimo_idx:
            y += gap_item
    return y, truncadas

def generar_pdf_castinnova(
    info: dict,
    nombre_origen: str,
    ref_ticket: str,
    ahora: datetime,
    modelo_usado: str,
    dictamen: list[str],
    acciones: list[str],
    es_fallback: bool,
    estado_cola: str,
    salida_pdf: Path,
    modo_origen: str = "",
) -> tuple[bool, str]:
    if FPDF is None:
        return False, "fpdf/fpdf2 no instalado (ejecuta: pip install fpdf2 matplotlib qrcode[pil] pillow)"

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(10, 8, 10)
    pdf.set_auto_page_break(False)
    pdf.add_page()

    fecha_txt = ahora.strftime("%d/%m/%Y %H:%M")

    # ---- Cabecera con logo y metadatos ----
    logo_path = _buscar_logo_castinnova()
    if logo_path is not None:
        try:
            logo_max_w, logo_max_h = 22.0, 10.5
            lw, lh = logo_max_w, 8.3
            if Image is not None:
                with Image.open(logo_path) as _lim:
                    iw, ih = _lim.size
                    if iw > 0 and ih > 0:
                        lscale = min(logo_max_w / iw, logo_max_h / ih)
                        lw, lh = iw * lscale, ih * lscale
            logo_y = 8.0 + (10.5 - lh) / 2.0
            pdf.image(str(logo_path), x=10.0, y=logo_y, w=lw, h=lh)
        except Exception as exc:
            aviso_key = f"logo_err:{logo_path}"
            if aviso_key not in _AVISOS_EMITIDOS:
                _AVISOS_EMITIDOS.add(aviso_key)
                registrar_log(f"Aviso logo: no se pudo cargar {logo_path} ({exc}); usando insignia vectorial.")
            _dibujar_logo_vectorial(pdf, 10.0, 8.0)
    else:
        if "logo_missing" not in _AVISOS_EMITIDOS:
            _AVISOS_EMITIDOS.add("logo_missing")
            registrar_log("Aviso logo: no se encontró docs_img/logo_castinnova.png; usando insignia vectorial.")
        _dibujar_logo_vectorial(pdf, 10.0, 8.0)

    pdf.set_xy(34.0, 9.5)
    pdf.set_text_color(*COLOR_NAVY)
    pdf.set_font("Helvetica", "B", 11.2)
    pdf.cell(166.0, 5.5, _pdf_safe("CASTINNOVA INFORMÁTICA - SISTEMAS, REDES Y AGRO-IOT"), ln=1, align="C")

    pdf.set_xy(34.0, 15.2)
    pdf.set_text_color(*COLOR_SUBTITLE)
    pdf.set_font("Helvetica", "I", 7.9)
    pdf.cell(
        166.0,
        4.2,
        _pdf_safe("Plataforma de Despliegue PXE, Mantenimiento Preventivo y Diagnóstico Asistido por IA"),
        ln=1,
        align="C",
    )

    pdf.set_xy(34.0, 19.6)
    pdf.set_font("Helvetica", "I", 7.8)
    pdf.cell(
        166.0,
        4.2,
        _pdf_safe(f"Técnico Responsable: Mohamed Moussa (2 ASIR B) | Ref: {ref_ticket} | Fecha: {fecha_txt}"),
        ln=1,
        align="C",
    )

    # ---- Franja azul principal ----
    pdf.set_fill_color(*COLOR_NAVY)
    pdf.set_draw_color(*COLOR_BORDER)
    pdf.set_line_width(0.2)
    pdf.rect(10.0, 27.5, 190.0, 6.8, style="DF")
    pdf.set_xy(10.0, 28.4)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9.3)
    modo = modo_origen or ("contingencia" if es_fallback else "ia")
    if modo == "resumen_local":
        titulo_banner = "INFORME DE AUDITORÍA TÉCNICA: DRON DJI TELLO (RESUMEN LOCAL)"
    elif modo == "contingencia":
        titulo_banner = "INFORME DE AUDITORÍA TÉCNICA: DRON DJI TELLO (CONTINGENCIA LOCAL)"
    else:
        titulo_banner = "INFORME DE AUDITORÍA TÉCNICA: DRON DJI TELLO (DEMO PATIO 360)"
    pdf.cell(190.0, 5.0, _pdf_safe(titulo_banner), ln=1, align="C")

    # ---- Seccion 1: Tabla 5x2 con datos reales del JSON ----
    pdf.set_xy(10.0, 36.8)
    pdf.set_text_color(*COLOR_NAVY)
    pdf.set_font("Helvetica", "B", 8.7)
    pdf.cell(190.0, 4.6, _pdf_safe("1. TELEMETRÍA DE VUELO, ENLACE WI-FI Y SUBSISTEMA DE CÁMARA"), ln=1, align="L")

    bateria_ini_txt = f"{info['bateria_pct']}%" if info["bateria_pct"] is not None else "N/D"
    if info["bateria_final_pct"] is not None:
        delta_b = _formatear_delta_pct(info["bateria_delta_pct"])
        bateria_celda = f"Batería: {bateria_ini_txt} -> {info['bateria_final_pct']}%" + (f" ({delta_b})" if delta_b else "") + " | Seg. >= 25%"
        bateria_qr = f"{bateria_ini_txt}->{info['bateria_final_pct']}%"
    else:
        bateria_celda = f"Batería Inicial: {bateria_ini_txt} (Seguridad >= 25%)"
        bateria_qr = bateria_ini_txt

    if info["temp_final_raw"] != "N/D":
        t_ini_s = info["temp_raw"].replace(" °C", "")
        t_fin_s = info["temp_final_raw"]
        temp_celda = f"Temperatura: {t_ini_s} -> {t_fin_s} ({info['etiqueta_termica']})"
        temp_qr = f"{t_ini_s}->{t_fin_s}"
    else:
        temp_celda = f"Temperatura Inicial: {info['temp_raw']} ({info['etiqueta_termica']})"
        temp_qr = info["temp_raw"]

    dur_txt = _formatear_duracion(info["duracion_vuelo_seg"])
    prueba_celda = (
        f"Prueba: {info['tipo_prueba']} | Duración: {dur_txt}"
        if info["duracion_vuelo_seg"] is not None
        else f"Clasificación: Micro-UAV ({info['tipo_prueba']})"
    )

    tof_media_txt = f"{info['tof_media']} cm" if info["tof_media"] is not None else "N/D"
    stream_txt = "Activa" if info["stream_activo"] else "Inactiva"
    fallos_corto = ", ".join(info["eventos_fallidos"]) if info["eventos_fallidos"] else "Ninguno"
    if len(fallos_corto) > 22:
        fallos_corto = fallos_corto[:20] + ".."

    filas = [
        (f"Dirección IP Dron: {info['ip_dron']}", f"Red Wi-Fi (SSID): {info['ssid_dron']}"),
        ("SDK / Protocolo: DJI Tello SDK 2.0 (UDP 8889)", prueba_celda),
        ("Modelo y Centro: Ryze / DJI Tello | IES Virgen del Carmen", temp_celda),
        (bateria_celda, f"Cámara UDP 11111: {stream_txt} | {info['frames_recibidos']} frames | {info['fotos_presentes_en_disco']}/{info['fotos_capturadas_count']} fotos"),
        (f"Altimetría ToF: Inicial {info['altura_tof_inicial']} cm | Media {tof_media_txt}", f"VPS Inferior: No exp. SDK | Fallos: {fallos_corto}"),
    ]

    y_tab = 42.0
    pdf.set_fill_color(*COLOR_TABLE_BG)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", 7.5)
    def _fit(txt: str, max_mm: float) -> str:
        s = _pdf_safe(txt)
        while len(s) > 4 and pdf.get_string_width(s) > max_mm:
            s = s[:-4] + "..."
        return s

    for col_izq, col_der in filas:
        pdf.set_xy(10.0, y_tab)
        ancho_celda_tab = 95.0 - 2.0 * float(getattr(pdf, "c_margin", 1.0)) - 0.5
        pdf.cell(95.0, 5.0, _fit("  " + col_izq, ancho_celda_tab), border=1, ln=0, align="L", fill=True)
        pdf.cell(95.0, 5.0, _fit("  " + col_der, ancho_celda_tab), border=1, ln=1, align="L", fill=True)
        y_tab += 5.0

    # ---- Seccion 2: Grafica dual Matplotlib ----
    y_s2 = y_tab + 3.0
    pdf.set_xy(10.0, y_s2)
    pdf.set_text_color(*COLOR_NAVY)
    pdf.set_font("Helvetica", "B", 8.7)
    pdf.cell(190.0, 4.6, _pdf_safe("2. PERFIL DE ALTURAS ToF (360°), BATERÍA (%) Y TEMPERATURA (°C)"), ln=1, align="L")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        chart_png = tmp_path / "chart.png"
        y_after_chart = y_s2 + 5.0
        if _generar_grafica_dual(info, chart_png):
            pdf.image(str(chart_png), x=11.0, y=y_after_chart, w=188.0, h=56.4)
            y_after_chart += 58.6
        else:
            pdf.set_xy(11.0, y_after_chart + 2.0)
            pdf.set_text_color(*COLOR_SUBTITLE)
            pdf.set_font("Helvetica", "I", 7.8)
            pdf.cell(188.0, 6.0, _pdf_safe("Gráfica no generada: instala matplotlib (pip install matplotlib)."), ln=1, align="C")
            y_after_chart += 10.0

        # ---- Preparacion de datos para S3, S4, S5 y miniaturas ----
        if modo == "resumen_local":
            titulo_s3 = "3. DICTAMEN TÉCNICO (RESUMEN LOCAL DETERMINISTA)"
        elif modo == "contingencia":
            titulo_s3 = "3. DICTAMEN TÉCNICO (CONTINGENCIA LOCAL OFFLINE - SIN RED)"
        else:
            titulo_s3 = f"3. DICTAMEN TÉCNICO (AUDITORÍA ASISTIDA POR IA - {modelo_usado.upper()})"

        if info["fotos_info"]:
            resumen_fotos = ", ".join(
                f"{f['nombre']} ({'OK' if f['existe'] else 'NO'}, {f['tamano_kb']} KB)"
                for f in info["fotos_info"][:4]
            )
        else:
            resumen_fotos = "Ninguna fotografía registrada en esta sesión."

        lineas_s5 = [
            f"Fotos verificadas en disco ({info['fotos_presentes_en_disco']}/{info['fotos_capturadas_count']}): {resumen_fotos}",
            f"Entorno y cola: OpenCV={info['opencv_estado']} | UDP 8890/11111 | Telemetría inicial={'OK' if info['telemetria_inicial'] else 'N/D'} | Cola={estado_cola}",
            "Límites SDK: sin métricas de ESC, corriente ni temperatura por motor; VPS inferior no disponible.",
        ]

        fotos_existentes = []
        for idx, f in enumerate(info["fotos_info"][:4], start=1):
            if f["existe"]:
                thumb = _preparar_miniatura(Path(f["ruta"]), tmp_path / f"thumb_{idx}.jpg")
                if thumb is not None:
                    tof_lbl = ""
                    if idx - 1 < len(info["alturas_por_cara"]) and isinstance(info["alturas_por_cara"][idx - 1], dict):
                        tof_lbl = f" | ToF {info['alturas_por_cara'][idx - 1].get('tof_cm', 'N/D')} cm"
                    fotos_existentes.append((thumb, f"Cara {idx}{tof_lbl}"))

        # Reserva minima para la tira de fotos (label 3.6 + separacion 3.8 + tarjeta >= 22.0 + margen 1.8)
        reserva_fotos_min = 31.6 if fotos_existentes else 2.0
        limite_texto_y = 244.5 - reserva_fotos_min
        alto_disponible = max(limite_texto_y - y_after_chart, 45.0)
        head_h = 4.6
        head_gap = 0.4

        dictamen_limpio = [str(x).strip() for x in dictamen if str(x).strip()] or ["Sin dictamen disponible."]
        acciones_limpio = [str(x).strip() for x in acciones if str(x).strip()] or ["Sin acciones adicionales."]

        # Seleccion adaptativa de escala para que TODAS las viñetas quepan sin omitir ni solapar
        niveles = [
            (7.8, 3.90, 0.55, 2.4),
            (7.4, 3.60, 0.45, 2.0),
            (7.0, 3.30, 0.35, 1.7),
            (6.6, 3.05, 0.30, 1.4),
            (6.2, 2.80, 0.25, 1.2),
            (5.8, 2.60, 0.20, 1.0),
            (5.4, 2.40, 0.16, 0.9),
        ]
        elegido = None
        for fs, lh, gi, gs in niveles:
            pdf.set_font("Helvetica", "", fs)
            e3 = _preparar_vinetas(pdf, dictamen_limpio)
            e4 = _preparar_vinetas(pdf, acciones_limpio)
            e5 = _preparar_vinetas(pdf, lineas_s5)
            h_tot = (
                3 * (head_h + head_gap)
                + _altura_vinetas(e3, lh, gi)
                + _altura_vinetas(e4, lh, gi)
                + _altura_vinetas(e5, lh, gi)
                + 2 * gs
            )
            if h_tot <= alto_disponible:
                elegido = (fs, lh, gi, gs, e3, e4, e5, h_tot, False)
                break

        cupo_s3 = cupo_s4 = cupo_s5 = None
        if elegido is None:
            # Caso extremo: conserva TODAS las viñetas recortando proporcionalmente cada exceso con "..."
            fs, lh, gi, gs = (5.4, 2.38, 0.15, 0.85)
            pdf.set_font("Helvetica", "", fs)
            e3 = _preparar_vinetas(pdf, dictamen_limpio)
            e4 = _preparar_vinetas(pdf, acciones_limpio)
            e5 = _preparar_vinetas(pdf, lineas_s5)
            fijo = 3 * (head_h + head_gap) + 2 * gs + sum(max(len(e) - 1, 0) for e in (e3, e4, e5)) * gi
            max_lineas_tot = max(int((alto_disponible - fijo) // lh), len(e3) + len(e4) + len(e5))

            def _repartir_lineas(env: list[list[str]], cuota: int) -> list[int]:
                cuotas = [1] * len(env)
                restante = max(cuota - len(env), 0)
                while restante > 0:
                    hubo = False
                    for idx_v, ls in enumerate(env):
                        if cuotas[idx_v] < len(ls) and restante > 0:
                            cuotas[idx_v] += 1
                            restante -= 1
                            hubo = True
                    if not hubo:
                        break
                return cuotas

            necesidad = [len(sum(e3, [])), len(sum(e4, [])), len(sum(e5, []))]
            minimos = [len(e3), len(e4), len(e5)]
            asignado = list(minimos)
            sobra = max(max_lineas_tot - sum(asignado), 0)
            while sobra > 0:
                progresa = False
                for si in (0, 1, 2):
                    if asignado[si] < necesidad[si] and sobra > 0:
                        asignado[si] += 1
                        sobra -= 1
                        progresa = True
                if not progresa:
                    break
            cupo_s3 = _repartir_lineas(e3, asignado[0])
            cupo_s4 = _repartir_lineas(e4, asignado[1])
            cupo_s5 = _repartir_lineas(e5, asignado[2])
            h_tot = alto_disponible
            elegido = (fs, lh, gi, gs, e3, e4, e5, h_tot, True)

        fs, lh, gi, gs, e3, e4, e5, h_tot, es_extremo = elegido
        # Distribuye un pequeno respiro si sobra espacio vertical y mantiene orden armonico
        sobra_v = max(limite_texto_y - (y_after_chart + h_tot), 0.0)
        extra_gap = min(sobra_v * 0.25, 4.5) if not es_extremo else 0.0
        truncadas_total = 0

        # ---- Seccion 3: Dictamen Tecnico (rojo oscuro) ----
        y_s3 = y_after_chart
        pdf.set_xy(10.0, y_s3)
        pdf.set_text_color(*COLOR_RED)
        pdf.set_font("Helvetica", "B", 8.7)
        pdf.cell(190.0, head_h, _pdf_safe(titulo_s3), ln=1, align="L")
        y_cur, tr3 = _escribir_vinetas_envueltas(
            pdf, e3, y_s3 + head_h + head_gap, lh, gi, fs, max_lineas_por_vineta=cupo_s3
        )
        truncadas_total += tr3

        # ---- Seccion 4: Protocolo de intervencion (verde oscuro) ----
        y_s4 = y_cur + gs + extra_gap
        pdf.set_xy(10.0, y_s4)
        pdf.set_text_color(*COLOR_GREEN)
        pdf.set_font("Helvetica", "B", 8.7)
        pdf.cell(190.0, head_h, _pdf_safe("4. PROTOCOLO DE INTERVENCIÓN Y ACCIONES PREVENTIVAS"), ln=1, align="L")
        y_cur, tr4 = _escribir_vinetas_envueltas(
            pdf, e4, y_s4 + head_h + head_gap, lh, gi, fs, max_lineas_por_vineta=cupo_s4
        )
        truncadas_total += tr4

        # ---- Seccion 5: Verificacion de evidencias y entorno ----
        y_s5 = y_cur + gs + extra_gap
        pdf.set_xy(10.0, y_s5)
        pdf.set_text_color(*COLOR_NAVY)
        pdf.set_font("Helvetica", "B", 8.7)
        pdf.cell(190.0, head_h, _pdf_safe("5. VERIFICACIÓN DE EVIDENCIAS Y ENTORNO (IES VIRGEN DEL CARMEN / CASTINNOVA)"), ln=1, align="L")
        y_cur, tr5 = _escribir_vinetas_envueltas(
            pdf, e5, y_s5 + head_h + head_gap, lh, gi, fs, max_lineas_por_vineta=cupo_s5
        )
        truncadas_total += tr5

        if truncadas_total > 0:
            registrar_log(
                f"Aviso PDF ({nombre_origen}): {truncadas_total} viñeta(s) fueron resumidas con '...' para ajustar una página A4."
            )

        # ---- Tira de 4 miniaturas reales (con proporcion exacta y siempre encima del pie) ----
        if fotos_existentes:
            y_img_label = max(y_cur + 1.2, 210.5)
            max_card_h = 242.5 - (y_img_label + 3.8)
            if max_card_h < 22.0:
                y_img_label = 242.5 - 3.8 - 22.0
                max_card_h = 22.0
            pdf.set_xy(10.0, y_img_label)
            pdf.set_text_color(*COLOR_NAVY)
            pdf.set_font("Helvetica", "B", 7.2)
            pdf.cell(190.0, 3.6, _pdf_safe("Evidencias fotográficas de la sesión (rotación 360°):"), ln=1, align="L")
            y_img = y_img_label + 3.8
            card_w = 44.5
            gap = 4.0
            card_h = min(27.0, max_card_h)
            for i, (thumb_path, etiqueta) in enumerate(fotos_existentes):
                cx = 10.0 + i * (card_w + gap)
                pdf.set_draw_color(*COLOR_LIGHT_BORDER)
                pdf.set_fill_color(255, 255, 255)
                pdf.rect(cx, y_img, card_w, card_h, style="DF")
                try:
                    max_w = card_w - 1.2
                    max_h = card_h - 4.4
                    if Image is not None:
                        with Image.open(thumb_path) as _im:
                            iw, ih = _im.size
                    else:
                        iw, ih = 4, 3
                    scale = min(max_w / max(iw, 1), max_h / max(ih, 1))
                    dw, dh = iw * scale, ih * scale
                    dx = cx + (card_w - dw) / 2.0
                    dy = y_img + 0.6 + (max_h - dh) / 2.0
                    pdf.image(str(thumb_path), x=dx, y=dy, w=dw, h=dh)
                except Exception:
                    pass
                pdf.set_xy(cx, y_img + card_h - 3.6)
                pdf.set_text_color(*COLOR_SUBTITLE)
                pdf.set_font("Helvetica", "", 6.2)
                pdf.cell(card_w, 3.2, _pdf_safe(etiqueta), ln=0, align="C")

        # ---- Pie de pagina con QR o codigo de barras Code 39 ----
        pdf.set_draw_color(*COLOR_LIGHT_BORDER)
        pdf.set_line_width(0.3)
        pdf.line(10.0, 244.5, 200.0, 244.5)

        modo_qr = (
            "RESUMEN-LOCAL"
            if modo == "resumen_local"
            else ("LOCAL" if modo == "contingencia" else modelo_usado)
        )
        qr_lineas = [
            f"CASTINNOVA | {ref_ticket}",
            f"JSON: {nombre_origen}",
            f"Batería: {bateria_qr}",
            f"Temp: {temp_qr}",
        ]
        if info["duracion_vuelo_seg"] is not None:
            qr_lineas.append(f"Duración: {dur_txt}")
        qr_lineas.extend([
            f"Fotos: {info['fotos_presentes_en_disco']}/{info['fotos_capturadas_count']}",
            f"Motor: {modo_qr}",
            f"SHA: {info['sha256_corto']}",
        ])
        qr_payload = "\n".join(qr_lineas)
        qr_png = tmp_path / "qr.png"
        tiene_qr = _generar_qr_png(qr_payload, qr_png)

        box_w = 152.0 if tiene_qr else 130.0
        pdf.set_fill_color(*COLOR_FOOTER_BG)
        pdf.set_draw_color(*COLOR_LIGHT_BORDER)
        pdf.rect(10.0, 247.0, box_w, 24.5, style="DF")

        modo_txt = (
            "Resumen local determinista (sin API)"
            if modo == "resumen_local"
            else ("Contingencia Local Offline" if modo == "contingencia" else f"Gemini API ({modelo_usado})")
        )
        pdf.set_text_color(*COLOR_NAVY)
        pdf.set_font("Helvetica", "B", 7.3)
        pdf.set_xy(12.5, 249.0)
        pdf.cell(box_w - 5.0, 3.8, _pdf_safe(f"TRAZABILIDAD DE AUDITORÍA  |  REF: {ref_ticket}"), ln=1, align="L")

        pdf.set_text_color(*COLOR_SUBTITLE)
        pdf.set_font("Helvetica", "", 6.9)
        pie_lineas = [
            f"Origen JSON: {nombre_origen}",
            f"Red: {info['ssid_dron']} ({info['ip_dron']}) | Motor: {modo_txt}",
            f"SHA-256: {info['sha256_corto']} | Cola: {estado_cola}",
            "2 ASIR B - IES Virgen del Carmen (Jaén) | CastInnova (CADE Jaén)",
        ]
        yp = 253.6
        for ln in pie_lineas:
            pdf.set_xy(12.5, yp)
            pdf.cell(box_w - 5.0, 3.8, _fit(ln, box_w - 6.0), ln=1, align="L")
            yp += 3.9

        if tiene_qr:
            pdf.image(str(qr_png), x=168.0, y=246.5, w=25.5, h=25.5)
            pdf.set_xy(164.0, 272.2)
            pdf.set_font("Helvetica", "", 6.1)
            pdf.set_text_color(*COLOR_SUBTITLE)
            pdf.cell(33.5, 3.0, _pdf_safe(ref_ticket), ln=0, align="C")
        else:
            _dibujar_code39(pdf, ref_ticket, x=144.0, y=249.0, w=55.5, h=15.0)
            pdf.set_xy(144.0, 264.8)
            pdf.set_font("Helvetica", "B", 6.8)
            pdf.set_text_color(*COLOR_NAVY)
            pdf.cell(55.5, 3.5, _pdf_safe(ref_ticket), ln=0, align="C")
            pdf.set_xy(144.0, 268.2)
            pdf.set_font("Helvetica", "", 5.6)
            pdf.set_text_color(*COLOR_SUBTITLE)
            pdf.cell(55.5, 3.0, _pdf_safe("Code 39 (instala qrcode[pil] para QR)"), ln=0, align="C")

        pdf.set_xy(10.0, 276.5)
        pdf.set_text_color(120, 130, 145)
        pdf.set_font("Helvetica", "I", 6.4)
        pdf.cell(
            190.0,
            3.5,
            _pdf_safe("Documento generado automáticamente por procesar_cola_AI.py  |  Página 1/1  |  Sin datos ESC/corriente simulados"),
            ln=0,
            align="C",
        )

        salida_pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.output(str(salida_pdf))

    return salida_pdf.is_file(), "QR" if tiene_qr else "Code39"


# ---------------- Resiliencia API (hilo daemon + presupuesto + fallback) ----------------
def llamar_modelo_con_timeout(client, modelo: str, prompt: str, timeout_sec: float):
    """Ejecuta generate_content en un hilo daemon para evitar bloqueos al salir si la red se cuelga."""
    resultado: py_queue.Queue = py_queue.Queue(maxsize=1)

    def _worker() -> None:
        try:
            resp = client.models.generate_content(
                model=modelo,
                contents=prompt,
            )
            resultado.put((True, resp))
        except Exception as exc:
            resultado.put((False, exc))

    hilo = threading.Thread(target=_worker, daemon=True, name=f"gemini-{modelo}")
    hilo.start()
    try:
        ok, valor = resultado.get(timeout=max(float(timeout_sec), 0.5))
    except py_queue.Empty as exc:
        raise TimeoutError(f"Timeout de {timeout_sec:.1f}s en {modelo}") from exc
    if ok:
        return valor
    raise valor


def _contiene_codigo_http(msg: str, codigos: tuple[str, ...]) -> bool:
    return any(re.search(rf"(?<![0-9]){c}(?![0-9])", msg) for c in codigos)


def clasificar_error_api(mensaje_error: str) -> str:
    msg = mensaje_error.lower()
    if _contiene_codigo_http(msg, ("401",)) or any(
        k in msg for k in ("unauthenticated", "api_key_invalid", "api key not valid")
    ):
        return "fatal_auth"
    if (_contiene_codigo_http(msg, ("403",)) or "permission_denied" in msg) and any(
        k in msg for k in ("api_key", "api key", "billing", "location is not supported", "region")
    ):
        return "fatal_auth"
    if any(
        k in msg
        for k in (
            "connecterror",
            "nameresolutionerror",
            "getaddrinfo",
            "gaierror",
            "network is unreachable",
            "winerror 10051",
            "winerror 11001",
        )
    ):
        return "fatal_net"
    if _contiene_codigo_http(msg, ("400",)) or any(
        k in msg for k in ("invalid_argument", "failed_precondition")
    ):
        return "fatal_request"
    if _contiene_codigo_http(msg, ("404", "403")) or any(
        k in msg for k in ("not_found", "is not found", "not supported", "permission_denied")
    ):
        return "skip_model"
    if _contiene_codigo_http(msg, ("503", "429", "500", "504")) or any(
        k in msg
        for k in (
            "unavailable",
            "resource_exhausted",
            "internal",
            "deadline_exceeded",
            "timeout",
            "overloaded",
        )
    ):
        return "retryable"
    return "other"


def generar_diagnostico_resiliente(
    client,
    prompt: str,
    info: dict,
    forzar_offline: bool,
    max_intentos: int = DEFAULT_MAX_INTENTOS,
    presupuesto_seg: float = DEFAULT_PRESUPUESTO_SEG,
    modelos_descartados: set[str] | None = None,
) -> tuple[list[str], list[str], str, bool, str]:
    if forzar_offline:
        motivo = "Modo --offline activado manualmente"
        d, a = generar_secciones_locales(info, motivo)
        return d, a, "local-rules-fallback", True, motivo

    if genai is None:
        motivo = "Librería google-genai no disponible en este intérprete"
        d, a = generar_secciones_locales(info, motivo)
        return d, a, "local-rules-fallback", True, motivo

    if client is None:
        motivo = "Variable GEMINI_API_KEY/GOOGLE_API_KEY no configurada"
        d, a = generar_secciones_locales(info, motivo)
        return d, a, "local-rules-fallback", True, motivo

    if not hay_internet_api(timeout=3.0):
        motivo = f"Sin acceso a {CONNECTIVITY_HOST}:{CONNECTIVITY_PORT} (posible conexión a {TELLO_SSID} o falta de red)"
        d, a = generar_secciones_locales(info, motivo)
        return d, a, "local-rules-fallback", True, motivo

    descartados = modelos_descartados if modelos_descartados is not None else set()
    activos = [m for m in obtener_modelos() if m not in descartados]
    if not activos:
        motivo = "Ningún modelo Gemini disponible en la cuenta (descartados por 404/403)"
        d, a = generar_secciones_locales(info, motivo)
        return d, a, "local-rules-fallback", True, motivo

    max_intentos = max(int(max_intentos), 1)
    presupuesto_seg = max(float(presupuesto_seg), 5.0)
    inicio = time.monotonic()
    deadline = inicio + presupuesto_seg
    schedule = BACKOFF_LARGO_SEG if (presupuesto_seg >= 90.0 and max_intentos >= 5) else BACKOFF_CORTO_SEG

    idx_modelo = 0
    intento = 0
    iteraciones = 0
    max_iteraciones = max_intentos + len(activos) + 2
    ultimo_error = "Sin respuesta de la API"

    while intento < max_intentos and activos and iteraciones < max_iteraciones:
        iteraciones += 1
        restante = deadline - time.monotonic()
        if restante <= 1.0:
            ultimo_error = f"Presupuesto agotado ({presupuesto_seg:.0f}s): {ultimo_error}"
            break

        modelo = activos[idx_modelo % len(activos)]
        timeout_actual = min(API_TIMEOUT_SEC, max(restante - 0.5, 1.0))
        intento += 1
        try:
            print(
                f"[IA] Probando {modelo} (intento {intento}/{max_intentos}, timeout {timeout_actual:.1f}s)..."
            )
            resp = llamar_modelo_con_timeout(client, modelo, prompt, timeout_actual)
            texto = (getattr(resp, "text", None) or "").strip()
            if texto:
                d, a = parsear_secciones_ia(texto, info)
                return d, a, modelo, False, ""
            ultimo_error = f"Respuesta vacía en {modelo}"
            idx_modelo += 1
        except TimeoutError as exc:
            ultimo_error = str(exc)
            print(f"[RETRY] {ultimo_error}")
            idx_modelo += 1
        except Exception as exc:
            ultimo_error = str(exc).replace("\n", " ").strip()
            tipo = clasificar_error_api(ultimo_error)
            if tipo in ("fatal_auth", "fatal_net", "fatal_request"):
                print(f"[FALLBACK] Error no reintentable ({tipo}): {ultimo_error[:120]}")
                d, a = generar_secciones_locales(info, ultimo_error[:200])
                return d, a, "local-rules-fallback", True, ultimo_error[:200]
            if tipo == "skip_model":
                print(f"[SKIP] Modelo {modelo} no disponible (404/403); omitiendo en esta ejecución.")
                descartados.add(modelo)
                activos.remove(modelo)
                intento -= 1  # No consume un reintento real por un nombre de modelo inválido
                if activos:
                    idx_modelo %= len(activos)
                ultimo_error = f"Modelo no disponible ({modelo}): {ultimo_error[:120]}"
                continue
            print(f"[RETRY] Error transitorio ({tipo}) en {modelo}: {ultimo_error[:120]}")
            idx_modelo += 1

        if intento < max_intentos and activos:
            restante_post = deadline - time.monotonic()
            margen_total = restante_post - 2.0
            if margen_total <= 0.25:
                ultimo_error = f"Presupuesto agotado ({presupuesto_seg:.0f}s): {ultimo_error}"
                break
            base = schedule[min(intento - 1, len(schedule) - 1)]
            jitter = random.uniform(0.0, 1.5 if presupuesto_seg >= 90.0 else 0.7)
            intentos_restantes = max(max_intentos - intento, 1)
            tope_por_intento = (
                margen_total
                if presupuesto_seg >= 90.0
                else max(1.0, margen_total / (intentos_restantes * 1.4))
            )
            pausa = min(base + jitter, margen_total, tope_por_intento)
            if pausa >= 0.25:
                print(f"[RETRY] Esperando {pausa:.1f}s antes del siguiente intento ({intento + 1}/{max_intentos})...")
                time.sleep(pausa)

    transcurrido = time.monotonic() - inicio
    motivo_final = f"Tras {intento} intento(s) en {transcurrido:.1f}s: {ultimo_error}"[:200]
    print(f"[FALLBACK] {motivo_final}")
    d, a = generar_secciones_locales(info, motivo_final)
    return d, a, "local-rules-fallback", True, motivo_final

# ---------------- Procesamiento de cola ----------------
def procesar_archivo(
    ruta_json: Path,
    client,
    forzar_offline: bool,
    max_intentos: int = DEFAULT_MAX_INTENTOS,
    presupuesto_seg: float = DEFAULT_PRESUPUESTO_SEG,
    modelos_descartados: set[str] | None = None,
) -> str:
    ahora = datetime.now()
    ts_file = ahora.strftime("%Y%m%d_%H%M%S")
    ts_iso = ahora.isoformat(timespec="seconds")

    try:
        datos = json.loads(ruta_json.read_text(encoding="utf-8"))
        if not isinstance(datos, dict):
            raise ValueError("El contenido JSON no es un objeto válido")
    except Exception as exc:
        destino = mover_sin_colision(ruta_json, ERROR_DIR, ts_file)
        registrar_log(f"JSON inválido {ruta_json.name} -> {destino.name}: {exc}")
        return "error"

    sha_corto = calcular_sha256_corto(ruta_json)
    ref_ticket = generar_ref_ticket(ruta_json.name, ahora)
    info = normalizar_datos(datos, sha256_corto=sha_corto)
    prompt = construir_prompt(info, ruta_json.name)

    dictamen, acciones, modelo_usado, es_fallback, motivo_fallo = generar_diagnostico_resiliente(
        client,
        prompt,
        info,
        forzar_offline,
        max_intentos=max_intentos,
        presupuesto_seg=presupuesto_seg,
        modelos_descartados=modelos_descartados,
    )

    if not es_fallback:
        salida_md = REPORTS_DIR / f"{ruta_json.stem}_gemini_{ts_file}.md"
        salida_pdf = REPORTS_DIR / f"CastInnova_Reporte_Tello_{ruta_json.stem}_{ts_file}.pdf"
        estado_cola = "processed/"
    else:
        salida_md = REPORTS_DIR / f"{ruta_json.stem}_contingencia_local.md"
        salida_pdf = REPORTS_DIR / f"CastInnova_Reporte_Tello_{ruta_json.stem}_contingencia_local.pdf"
        estado_cola = "queue/ (pendiente)"

    modo_actual = "contingencia" if es_fallback else "ia"
    contenido_md = construir_markdown_informe(
        info, ruta_json.name, ref_ticket, ts_iso, modelo_usado,
        dictamen, acciones, es_fallback, motivo_fallo, modo_origen=modo_actual,
    )
    salida_md.write_text(contenido_md, encoding="utf-8")

    pdf_ok, pdf_info = generar_pdf_castinnova(
        info, ruta_json.name, ref_ticket, ahora, modelo_usado,
        dictamen, acciones, es_fallback, estado_cola, salida_pdf,
        modo_origen=modo_actual,
    )
    pdf_tag = f"{salida_pdf.name} [{pdf_info}]" if pdf_ok else f"SIN_PDF ({pdf_info})"

    if not es_fallback:
        mover_sin_colision(ruta_json, PROCESSED_DIR, ts_file)
        registrar_log(f"Procesado {ruta_json.name} -> {salida_md.name} | {pdf_tag} (modelo={modelo_usado})")
        return "ia"

    registrar_log(f"Contingencia local {ruta_json.name} -> {salida_md.name} | {pdf_tag} (mantenido en queue/)")
    return "local"


def main() -> int:
    configurar_consola_utf8()

    parser = argparse.ArgumentParser(
        description="Procesa la cola de sesiones Tello generando Markdown + PDF estilo CastInnova (grafica + QR/Code39)."
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Fuerza el motor local sin consultar la API de Gemini.",
    )
    parser.add_argument(
        "--solo-pdf",
        type=str,
        default="",
        help="Regenera un PDF + MD desde un archivo JSON existente (ej. en processed/) sin moverlo.",
    )
    parser.add_argument(
        "--max-intentos",
        type=int,
        default=DEFAULT_MAX_INTENTOS,
        help=f"Máximo de intentos de conexión a Gemini por archivo (defecto: {DEFAULT_MAX_INTENTOS}; segundo plano ej.: 7).",
    )
    parser.add_argument(
        "--presupuesto-seg",
        type=float,
        default=DEFAULT_PRESUPUESTO_SEG,
        help=f"Tiempo máximo total en segundos por archivo para reintentos API (defecto: {int(DEFAULT_PRESUPUESTO_SEG)}; segundo plano ej.: 120).",
    )
    parser.add_argument(
        "--listar-modelos",
        action="store_true",
        help="Lista los modelos Gemini accesibles con tu clave API (leyendo .env o entorno) y sale.",
    )
    args = parser.parse_args()

    if args.max_intentos < 1:
        parser.error("--max-intentos debe ser >= 1")
    if args.presupuesto_seg < 5:
        parser.error("--presupuesto-seg debe ser >= 5")

    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    cargar_env_local()

    # Modo utilidad: comprobar qué modelos Gemini están activos en la cuenta
    if args.listar_modelos:
        if genai is None:
            registrar_log("Librería google-genai no instalada en este intérprete.")
            return 1
        api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        if not api_key:
            registrar_log("Variable GEMINI_API_KEY/GOOGLE_API_KEY no configurada (revisa .env o entorno).")
            return 1
        if not hay_internet_api(timeout=3.0):
            registrar_log(f"Sin acceso a {CONNECTIVITY_HOST}:{CONNECTIVITY_PORT}.")
            return 1
        try:
            client = genai.Client(api_key=api_key)
            nombres = sorted(
                m.name
                for m in client.models.list()
                if "gemini" in (getattr(m, "name", "") or "").lower()
            )
            print(f"[MODELOS] Encontrados {len(nombres)} modelos Gemini en esta cuenta:")
            for n in nombres:
                print(f"  - {n}")
            return 0
        except Exception as exc:
            registrar_log(f"Error al listar modelos Gemini: {exc}")
            return 1

    # Modo utilidad: regenerar PDF + MD de una sesión existente sin moverla ni llamar a la API
    if args.solo_pdf:
        ruta = Path(args.solo_pdf)
        if not ruta.is_file():
            registrar_log(f"No se encontró el JSON indicado en --solo-pdf: {ruta}")
            return 1
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            if not isinstance(datos, dict):
                raise ValueError("El contenido JSON no es un objeto válido")
        except Exception as exc:
            registrar_log(f"JSON inválido en --solo-pdf ({ruta.name}): {exc}")
            return 1

        ruta_resuelta = ruta.resolve()
        try:
            rel_parent = ruta_resuelta.parent.relative_to(BASE_DIR.resolve())
            estado_cola = f"{rel_parent.as_posix()}/" if str(rel_parent) != "." else "./"
        except ValueError:
            estado_cola = f"{ruta_resuelta.parent.name}/" if ruta_resuelta.parent.name else "./"

        ahora = datetime.now()
        ts_file = ahora.strftime("%Y%m%d_%H%M%S")
        ts_iso = ahora.isoformat(timespec="seconds")
        ref_ticket = generar_ref_ticket(ruta.name, ahora)
        info = normalizar_datos(datos, sha256_corto=calcular_sha256_corto(ruta))
        dictamen, acciones = generar_secciones_locales(info)

        salida_md = REPORTS_DIR / f"{ruta.stem}_resumen_local_{ts_file}.md"
        contenido_md = construir_markdown_informe(
            info,
            ruta.name,
            ref_ticket,
            ts_iso,
            "resumen-local",
            dictamen,
            acciones,
            es_fallback=False,
            modo_origen="resumen_local",
        )
        salida_md.write_text(contenido_md, encoding="utf-8")

        salida_pdf = REPORTS_DIR / f"CastInnova_Reporte_Tello_{ruta.stem}_resumen_local_{ts_file}.pdf"
        ok, detalle = generar_pdf_castinnova(
            info,
            ruta.name,
            ref_ticket,
            ahora,
            "resumen-local",
            dictamen,
            acciones,
            es_fallback=False,
            estado_cola=estado_cola,
            salida_pdf=salida_pdf,
            modo_origen="resumen_local",
        )
        pdf_tag = f"{salida_pdf.name} [{detalle}]" if ok else f"SIN_PDF ({detalle})"
        registrar_log(f"Regeneración directa {ruta.name} -> {salida_md.name} | {pdf_tag} (origen={estado_cola})")
        return 0 if ok else 1

    archivos = sorted(QUEUE_DIR.glob("*.json"))
    if not archivos:
        registrar_log("Cola vacía: no hay archivos .json pendientes en queue/.")
        return 0

    client = None
    if not args.offline and genai is not None:
        api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        if api_key:
            try:
                client = genai.Client(api_key=api_key)
            except Exception as exc:
                registrar_log(f"Aviso al inicializar cliente Gemini: {exc}")

    conteo = {"ia": 0, "local": 0, "error": 0}
    modelos_descartados: set[str] = set()
    for ruta in archivos:
        try:
            estado = procesar_archivo(
                ruta,
                client,
                args.offline,
                max_intentos=args.max_intentos,
                presupuesto_seg=args.presupuesto_seg,
                modelos_descartados=modelos_descartados,
            )
            conteo[estado] += 1
        except Exception as exc:
            conteo["error"] += 1
            registrar_log(f"Error inesperado con {ruta.name}: {exc}")

    print(
        f"[RESUMEN] IA={conteo['ia']} | Contingencia_Local={conteo['local']} | Errores_JSON={conteo['error']}"
    )
    return 0 if conteo["error"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
