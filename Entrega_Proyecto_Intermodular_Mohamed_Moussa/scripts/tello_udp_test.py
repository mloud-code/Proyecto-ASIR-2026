import socket
import sys
import time
import json
from pathlib import Path
from datetime import datetime


TELLO_IP = "192.168.10.1"
TELLO_CMD_PORT = 8889
TELLO_STATE_PORT = 8890

BASE_DIR = Path(__file__).resolve().parent
QUEUE_DIR = BASE_DIR / "queue"
LOG_FILE = BASE_DIR / "tello_udp_test.log"


def escribir_log(mensaje):
    marca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linea = f"[{marca}] {mensaje}"
    print(linea)
    try:
        QUEUE_DIR.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except OSError:
        pass


def vaciar_buffer(sock):
    sock.setblocking(False)
    try:
        while True:
            sock.recvfrom(1024)
    except BlockingIOError:
        pass
    except OSError:
        pass
    finally:
        sock.setblocking(True)


def enviar_comando(sock, comando, reintentos=2, espera=3.0):
    for intento in range(1, reintentos + 2):
        vaciar_buffer(sock)
        sock.settimeout(espera)
        try:
            sock.sendto(comando.encode("utf-8"), (TELLO_IP, TELLO_CMD_PORT))
            while True:
                datos, addr = sock.recvfrom(1024)
                if addr[0] != TELLO_IP:
                    continue
                respuesta = datos.decode("utf-8", errors="replace").strip()
                if respuesta.lower() == "ok" or respuesta.replace(".", "", 1).isdigit():
                    return respuesta
                return respuesta
        except socket.timeout:
            escribir_log(f"Sin respuesta a '{comando}' (intento {intento})")
        except OSError as exc:
            escribir_log(f"Error de red enviando '{comando}': {exc}")
            break
    return None


def leer_telemetria(sock_estado, duracion=2.0):
    sock_estado.settimeout(0.5)
    limite = time.monotonic() + duracion
    ultima_trama = ""
    while time.monotonic() < limite:
        try:
            datos, addr = sock_estado.recvfrom(1024)
            if addr[0] == TELLO_IP:
                ultima_trama = datos.decode("utf-8", errors="replace").strip()
        except socket.timeout:
            continue
        except OSError:
            break
    return ultima_trama


def guardar_en_cola(registro):
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    destino = QUEUE_DIR / f"tello_sesion_{sello}.json"
    with destino.open("w", encoding="utf-8") as f:
        json.dump(registro, f, indent=2, ensure_ascii=False)
    escribir_log(f"Registro guardado en cola: {destino.name}")
    return destino


def ejecutar_prueba():
    inicio_iso = datetime.now().isoformat(timespec="seconds")
    eventos = []
    bateria_pct = None
    telemetria = ""

    sock_cmd = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock_cmd.bind(("0.0.0.0", 0))

    sock_state = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock_state.bind(("0.0.0.0", TELLO_STATE_PORT))
    except OSError as exc:
        escribir_log(f"Aviso en puerto de estado {TELLO_STATE_PORT}: {exc}")

    try:
        escribir_log(f"Iniciando conexion UDP con {TELLO_IP}:{TELLO_CMD_PORT}")
        resp_sdk = enviar_comando(sock_cmd, "command", reintentos=2, espera=3.0)
        eventos.append({"comando": "command", "respuesta": resp_sdk})
        if resp_sdk is None:
            escribir_log("No se recibio 'ok' al activar SDK; se cierra la prueba de forma segura")
            return

        resp_bat = enviar_comando(sock_cmd, "battery?", reintentos=1, espera=2.5)
        eventos.append({"comando": "battery?", "respuesta": resp_bat})
        if resp_bat and resp_bat.isdigit():
            bateria_pct = int(resp_bat)

        telemetria = leer_telemetria(sock_state, duracion=2.0)

        # Secuencia corta en interior; se mantiene en rango reducido por flujo optico
        for mov in ("forward 25", "back 25"):
            resp_mov = enviar_comando(sock_cmd, mov, reintentos=1, espera=4.0)
            eventos.append({"comando": mov, "respuesta": resp_mov})
            time.sleep(1.0)

    except KeyboardInterrupt:
        escribir_log("Prueba detenida por el usuario; enviando aterrizaje de seguridad")
    finally:
        try:
            sock_cmd.settimeout(2.5)
            sock_cmd.sendto(b"land", (TELLO_IP, TELLO_CMD_PORT))
            sock_cmd.recvfrom(1024)
        except OSError:
            pass
        sock_cmd.close()
        sock_state.close()

    fin_iso = datetime.now().isoformat(timespec="seconds")
    registro = {
        "equipo": "DJI Tello",
        "ip_dron": TELLO_IP,
        "subred_aislada": "192.168.10.0/24",
        "inicio": inicio_iso,
        "fin": fin_iso,
        "bateria_porcentaje": bateria_pct,
        "telemetria_udp_8890": telemetria,
        "comandos": eventos,
    }
    guardar_en_cola(registro)


if __name__ == "__main__":
    try:
        ejecutar_prueba()
    except Exception as exc:
        escribir_log(f"Fallo inesperado en tello_udp_test: {exc}")
        sys.exit(1)
