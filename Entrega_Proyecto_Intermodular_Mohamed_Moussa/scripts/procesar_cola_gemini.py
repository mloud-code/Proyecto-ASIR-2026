import os
import shutil
import socket
import sys
from datetime import datetime
from pathlib import Path

try:
    from google import genai
except ImportError:
    print("Falta instalar 'google-genai'. Ejecuta: pip install google-genai")
    sys.exit(1)


BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent if BASE_DIR.name.lower() == "scripts" else BASE_DIR
QUEUE_DIR = PROJECT_DIR / "queue"
PROCESSED_DIR = PROJECT_DIR / "processed"
REPORTS_DIR = PROJECT_DIR / "reports"
LOG_FILE = PROJECT_DIR / "procesar_cola_gemini.log"

GEMINI_HOST = "generativelanguage.googleapis.com"
GEMINI_PORT = 443
MODELO_GEMINI = "gemini-3.5-flash-lite"


def guardar_log(mensaje):
    marca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linea = f"[{marca}] {mensaje}"
    try:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except OSError:
        pass


def hay_internet(timeout=3):
    try:
        with socket.create_connection((GEMINI_HOST, GEMINI_PORT), timeout=timeout):
            return True
    except OSError:
        return False


def analizar_registro(client, ruta_archivo):
    contenido = ruta_archivo.read_text(encoding="utf-8", errors="replace")
    if len(contenido) > 20000:
        contenido = contenido[:20000]

    instruccion = f"""Eres tecnico de soporte y sistemas en CastInnova Informatica.
Revisa este registro de prueba tecnica (red, dron o nodos del laboratorio)
y redacta un informe breve en espanol con: estado general, incidencias detectadas
y acciones recomendadas. Usa texto plano claro sin adornos.

Archivo: {ruta_archivo.name}
Contenido:
{contenido}"""

    respuesta = client.models.generate_content(
        model=MODELO_GEMINI,
        contents=instruccion,
    )
    texto = getattr(respuesta, "text", None)
    if not texto or not texto.strip():
        raise ValueError("La respuesta de Gemini llego vacia")
    return texto.strip()


def procesar_cola():
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    pendientes = sorted(
        [f for f in QUEUE_DIR.iterdir() if f.is_file() and not f.name.startswith(".")],
        key=lambda p: p.stat().st_mtime,
    )
    if not pendientes:
        return

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        guardar_log("Cola pendiente pero GEMINI_API_KEY no esta definida")
        return

    if not hay_internet(timeout=3):
        guardar_log("Cola pendiente pero no hay conexion TCP hacia Gemini en el puerto 443")
        return

    try:
        client = genai.Client(api_key=api_key)
    except Exception as exc:
        guardar_log(f"Error inicializando cliente Gemini: {exc}")
        return

    for archivo in pendientes:
        try:
            informe = analizar_registro(client, archivo)
            sello = datetime.now().strftime("%Y%m%d_%H%M%S")
            salida = REPORTS_DIR / f"{archivo.stem}_gemini_{sello}.md"
            salida.write_text(informe + "\n", encoding="utf-8")
            shutil.move(str(archivo), str(PROCESSED_DIR / archivo.name))
            guardar_log(f"Procesado {archivo.name} -> {salida.name}")
        except Exception as err:
            guardar_log(f"Error con {archivo.name}: {err}")


if __name__ == "__main__":
    try:
        procesar_cola()
    except Exception as exc:
        guardar_log(f"Fallo general en procesar_cola_gemini: {exc}")
        sys.exit(1)