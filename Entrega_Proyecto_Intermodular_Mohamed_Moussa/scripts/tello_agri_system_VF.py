import time
import sys
import csv
import os
import re
import json
import socket
import threading
import logging
from datetime import datetime

MODO_DEBUG = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR) if os.path.basename(BASE_DIR).lower() == "scripts" else BASE_DIR
REPORTS_DIR = os.path.join(PROJECT_DIR, "reports")
QUEUE_DIR = os.path.join(PROJECT_DIR, "queue")
os.makedirs(REPORTS_DIR, exist_ok=True)
logging.basicConfig(level=logging.ERROR)

logger_castinnova = logging.getLogger("CastInnova")
logger_castinnova.setLevel(logging.DEBUG if MODO_DEBUG else logging.INFO)
logger_castinnova.propagate = False

formato_log = logging.Formatter('[%(asctime)s] [%(levelname)s] %(message)s', datefmt='%H:%M:%S')

log_path = os.path.join(REPORTS_DIR, "CastInnova_Debug.log")
archivo_handler = logging.FileHandler(log_path, mode='w', encoding='utf-8')
archivo_handler.setFormatter(formato_log)
consola_handler = logging.StreamHandler(sys.stdout)
consola_handler.setFormatter(formato_log)

logger_castinnova.addHandler(archivo_handler)
logger_castinnova.addHandler(consola_handler)


def debug_log(mensaje, nivel="INFO"):
    if nivel == "DEBUG" and MODO_DEBUG:
        logger_castinnova.debug(f"[DEBUG] {mensaje}")
    elif nivel == "WARN":
        logger_castinnova.warning(f"[ADVERTENCIA] {mensaje}")
    elif nivel == "ERROR":
        logger_castinnova.error(f"[ERROR DETECTADO] {mensaje}")
    else:
        logger_castinnova.info(f"[OK] {mensaje}")


try:
    from fpdf import FPDF
except ImportError:
    print("[!] ERROR CRÍTICO: Falta 'fpdf'. Instala con: pip install fpdf")
    sys.exit(1)

try:
    import qrcode
except ImportError:
    print("[!] ERROR CRÍTICO: Falta 'qrcode'. Instala con: pip install qrcode[pil]")
    sys.exit(1)

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    print("[!] ERROR CRÍTICO: Falta 'matplotlib'. Instala con: pip install matplotlib")
    sys.exit(1)

try:
    from google import genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

# ==============================================================================
# CASTINNOVA INFORMÁTICA - AUDITORÍA DE INFRAESTRUCTURA, SISTEMAS Y AGRO-IOT
# Presentación Técnica / Proyecto ASIR - Autor: Mohamed Moussa
# Modo híbrido: detección automática de hardware real + perfiles estándar
# ==============================================================================

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

INVENTARIO_CASTINNOVA = {
    "Pasta térmica K5 Pro": True,
    "Boquillas TeeJet / Hélices Agras": False,
    "Batería DJI Tello (1100mAh)": False,
    "Juego de Hélices / Protectores DJI Tello": True,
    "Módulo ESP32-WROOM-32U (Conector U.FL)": False,
    "Antena Direccional 8dBi (Wi-Fi / LoRa)": True,
    "Batería OEM Lenovo ThinkPad (57Wh)": False,
    "SSD NVMe Enterprise 1TB (Reserva RAID)": True,
    "Switch SICSOLINK 2.5GbE": True
}


def localizar_logo():
    candidatos = [
        os.path.join(REPORTS_DIR, "logo_castinnova.png"),
        os.path.join(PROJECT_DIR, "docs_img", "logo_castinnova.png"),
        os.path.join(PROJECT_DIR, "logo_castinnova.png"),
        os.path.join(os.path.dirname(PROJECT_DIR), "logo_castinnova.png"),
        os.path.join(os.path.dirname(PROJECT_DIR), "docs_img", "logo_castinnova.png"),
    ]
    for ruta in candidatos:
        if os.path.exists(ruta):
            return ruta
    return None


def _vaciar_buffer_udp(sock):
    sock.setblocking(False)
    while True:
        try:
            sock.recvfrom(1024)
        except OSError:
            break


def _enviar_udp_tello(sock, ip, port, comando, timeout=1.5, reintentos=1):
    for _ in range(reintentos + 1):
        _vaciar_buffer_udp(sock)
        deadline = time.monotonic() + timeout
        try:
            sock.sendto(comando.encode("utf-8"), (ip, port))
            while time.monotonic() < deadline:
                restante = max(0.05, deadline - time.monotonic())
                sock.settimeout(restante)
                datos, addr = sock.recvfrom(1024)
                if addr[0] == ip:
                    return datos.decode("utf-8", errors="replace").strip()
        except OSError:
            pass
        time.sleep(0.15)
    return None


def sondear_tello_real(ip="192.168.10.1", cmd_port=8889, state_port=8890):
    """Comprueba si hay un DJI Tello real conectado y lee su telemetría sin despegar."""
    sock_cmd = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock_state = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock_cmd.bind(("0.0.0.0", 0))
        resp_sdk = _enviar_udp_tello(sock_cmd, ip, cmd_port, "command", timeout=1.5, reintentos=1)
        if not resp_sdk or resp_sdk.lower() != "ok":
            return None

        time.sleep(0.15)
        resp_bat = _enviar_udp_tello(sock_cmd, ip, cmd_port, "battery?", timeout=2.0, reintentos=1)
        time.sleep(0.15)
        resp_temp = _enviar_udp_tello(sock_cmd, ip, cmd_port, "temp?", timeout=2.0, reintentos=1)
        time.sleep(0.15)
        resp_sn = _enviar_udp_tello(sock_cmd, ip, cmd_port, "sn?", timeout=2.0, reintentos=1)
        time.sleep(0.15)
        resp_sdk_ver = _enviar_udp_tello(sock_cmd, ip, cmd_port, "sdk?", timeout=1.5, reintentos=1)

        trama_estado = ""
        try:
            sock_state.bind(("0.0.0.0", state_port))
            sock_state.settimeout(0.4)
            fin_lectura = time.monotonic() + 1.5
            while time.monotonic() < fin_lectura:
                try:
                    datos, addr = sock_state.recvfrom(1024)
                    if addr[0] == ip:
                        trama_estado = datos.decode("utf-8", errors="replace").strip()
                        break
                except socket.timeout:
                    continue
        except OSError:
            pass

        campos = {}
        for par in trama_estado.split(";"):
            if ":" in par:
                k, v = par.split(":", 1)
                campos[k.strip()] = v.strip()

        bat_pct = None
        if resp_bat and resp_bat.isdigit() and 0 <= int(resp_bat) <= 100:
            bat_pct = int(resp_bat)
        elif campos.get("bat", "").isdigit():
            bat_pct = int(campos["bat"])

        temp_min, temp_max = None, None
        if resp_temp:
            nums = re.findall(r"-?\d+", resp_temp)
            if len(nums) >= 2:
                temp_min, temp_max = int(nums[0]), int(nums[1])
            elif len(nums) == 1:
                temp_min = temp_max = int(nums[0])
        if temp_min is None and campos.get("templ", "").lstrip("-").isdigit():
            temp_min = int(campos["templ"])
        if temp_max is None and campos.get("temph", "").lstrip("-").isdigit():
            temp_max = int(campos["temph"])

        return {
            "ip": ip,
            "sdk_resp": resp_sdk,
            "sdk_ver": resp_sdk_ver or "2.0",
            "sn": resp_sn or "No reportado",
            "bateria": bat_pct,
            "temp_min": temp_min,
            "temp_max": temp_max,
            "pitch": campos.get("pitch", "N/D"),
            "roll": campos.get("roll", "N/D"),
            "yaw": campos.get("yaw", "N/D"),
            "agx": campos.get("agx", "N/D"),
            "agy": campos.get("agy", "N/D"),
            "agz": campos.get("agz", "N/D"),
            "tof": campos.get("tof", "N/D"),
            "baro": campos.get("baro", "N/D"),
            "trama_raw": trama_estado,
        }
    except OSError:
        return None
    finally:
        sock_cmd.close()
        sock_state.close()


def sondear_servidor_fog(ip="192.168.1.10", timeout=0.35):
    """Comprueba puertos reales de VM1-CI-SRV-PXE01 y mide su latencia TCP en ms."""
    puertos = [(80, "HTTP/PXE"), (443, "HTTPS FOG"), (21, "VSFTPD")]
    latencias = {}
    for puerto, nombre in puertos:
        inicio = time.perf_counter()
        try:
            with socket.create_connection((ip, puerto), timeout=timeout):
                latencias[nombre] = round((time.perf_counter() - inicio) * 1000.0, 2)
        except OSError:
            pass
    return latencias if latencias else None


def construir_perfil_tello_real(datos_tello):
    bat = datos_tello["bateria"]
    tmin = datos_tello["temp_min"]
    tmax = datos_tello["temp_max"]
    sn = datos_tello["sn"]
    pitch = datos_tello["pitch"]
    roll = datos_tello["roll"]
    yaw = datos_tello["yaw"]
    tof = datos_tello["tof"]
    baro = datos_tello["baro"]

    bat_txt = f"{bat}%" if bat is not None else "Sin lectura"
    if tmin is not None and tmax is not None:
        temp_txt = f"{tmin}-{tmax}°C"
    else:
        temp_txt = "Sin lectura"

    diagnosticos = [
        f"- ENLACE UDP REAL: DJI Tello en {datos_tello['ip']} operativo (SDK {datos_tello['sdk_ver']}). IMU: Pitch {pitch}°, Roll {roll}°, Yaw {yaw}°."
    ]
    acciones = []
    repuestos = []

    if bat is None:
        diagnosticos.append("- BATERÍA: Sin lectura de carga; despegue bloqueado por seguridad.")
        acciones.append("- Revisar contactos de batería y repetir consulta battery? antes de volar.")
    elif bat < 25:
        diagnosticos.append(f"- ALERTA BATERÍA ({bat}%): Carga baja para prueba controlada en interior.")
        acciones.append("- Cargar o sustituir la batería LiPo (1100mAh) antes de volar.")
        repuestos.append("Batería DJI Tello (1100mAh)")
    else:
        diagnosticos.append(f"- BATERÍA OPERATIVA ({bat}%): Nivel válido para demostración en interior.")

    if tmax is not None and tmax >= 75:
        diagnosticos.append(f"- ALERTA TÉRMICA ({tmax}°C): Temperatura alta en placa principal; sin telemetría ESC por motor (motores brushed).")
        acciones.append("- Apagar el dron y dejar enfriar 10 minutos antes de volver a encender.")
    else:
        diagnosticos.append(f"- TÉRMICA Y MOTORES ({temp_txt}): Rango normal. Telemetría ESC individual no soportada (motores brushed sin sensor por motor).")

    if not acciones:
        acciones.append("- Inspección visual de hélices y protectores antes del vuelo; usar tello_udp_test.py para despegue controlado.")

    return {
        "id_grafico": "dron_real",
        "es_real": True,
        "datos_grafico": {
            "bat": bat if bat is not None else 0,
            "temp_min": tmin if tmin is not None else 0,
            "temp_max": tmax if tmax is not None else 0,
        },
        "datos_crudos_real": datos_tello,
        "tipo": "Dron Físico DJI Tello (En Vivo)",
        "ip": datos_tello["ip"],
        "mac": "Wi-Fi TELLO (192.168.10.0/24)",
        "os": f"Ryze/DJI Tello SDK {datos_tello['sdk_ver']}",
        "sec1_titulo": "1. TELEMETRÍA REAL EN VIVO (UDP 8889/8890) - DJI TELLO",
        "sec2_titulo": "2. NIVEL REAL DE BATERÍA Y TEMPERATURA INTERNA DEL DRON",
        "extra": {
            "Modo de Auditoría": "HARDWARE REAL (Solo lectura, sin despegue)",
            "Número de Serie": str(sn)[:36],
            "Batería / Temp": f"{bat_txt} | {temp_txt}",
            "IMU (Pitch/Roll/Yaw)": f"{pitch}° / {roll}° / {yaw}°",
            "Sensores ToF / Baro": f"ToF: {tof} cm | Baro: {baro}",
            "Telemetría ESC": "No soportada (motores brushed)"
        },
        "diagnostico_base": "\n".join(diagnosticos),
        "plan_mantenimiento": "\n".join(acciones),
        "repuestos": repuestos
    }


class CastInnovaDiagnostics:
    def __init__(self, datos_dispositivo, indice_nodo=1):
        if not isinstance(datos_dispositivo, dict):
            datos_dispositivo = {}

        self.indice = indice_nodo
        self.id_grafico = str(datos_dispositivo.get("id_grafico", f"nodo_{indice_nodo}"))
        self.es_real = bool(datos_dispositivo.get("es_real", False))
        self.datos_grafico = datos_dispositivo.get("datos_grafico", {})
        self.datos_crudos_real = datos_dispositivo.get("datos_crudos_real", None)

        self.tipo = str(datos_dispositivo.get("tipo", "Desconocido"))
        self.ip = str(datos_dispositivo.get("ip", "0.0.0.0"))
        self.mac = str(datos_dispositivo.get("mac", "00:00:00:00:00:00"))
        self.firmware_os = str(datos_dispositivo.get("os", "N/A"))

        self.sec1_titulo = str(datos_dispositivo.get("sec1_titulo", "1. IDENTIFICACIÓN TÉCNICA DEL NODO Y PARÁMETROS OPERATIVOS"))
        self.sec2_titulo = str(datos_dispositivo.get("sec2_titulo", "2. ANÁLISIS GRÁFICO DE RENDIMIENTO Y ESTABILIDAD"))

        extra_data = datos_dispositivo.get("extra", {})
        self.detalles_extra = extra_data if isinstance(extra_data, dict) else {}

        self.ai_source = "MOTOR DE AUDITORÍA CASTINNOVA (REGLAS TÉCNICAS)"
        self.ai_diagnosis_result = str(datos_dispositivo.get("diagnostico_base", "- Equipo verificado correctamente."))
        self.ai_recommended_fix = str(datos_dispositivo.get("plan_mantenimiento", "- Mantener plan de revisión preventiva."))
        self.repuestos_necesarios = list(datos_dispositivo.get("repuestos", []))

        self.ticket_ref = f"TKT-{datetime.now().strftime('%y%m')}-N0{self.indice}-{str(id(self))[-3:]}"
        self.reporte_generado = False

        caracteres_prohibidos = ['/', '\\', '?', '%', '*', ':', '|', '"', '<', '>', '(', ')']
        nombre_limpio = self.tipo
        for char in caracteres_prohibidos:
            nombre_limpio = nombre_limpio.replace(char, '')

        nombre_seguro = "_".join(nombre_limpio.strip().split())[:22]
        self.fecha_hora = datetime.now().strftime('%Y%m%d_%H%M%S')

        self.csv_filename = os.path.join(REPORTS_DIR, f"CastInnova_Datos_{self.indice}_{nombre_seguro}_{self.fecha_hora}.csv")
        self.pdf_filename = os.path.join(REPORTS_DIR, f"CastInnova_Reporte_{self.indice}_{nombre_seguro}_{self.fecha_hora}.pdf")
        self.qr_filename = os.path.join(REPORTS_DIR, f"QR_{self.ticket_ref}.png")
        self.chart_filename = os.path.join(REPORTS_DIR, f"Chart_{self.ticket_ref}.png")

    def _limpiar_texto_pdf(self, texto):
        if texto is None:
            return ""
        return str(texto).encode('latin-1', 'replace').decode('latin-1')

    def _encolar_si_offline(self):
        """Si es hardware real y no hubo internet para Gemini, guarda el registro en queue/."""
        if not self.es_real or not self.datos_crudos_real:
            return
        try:
            os.makedirs(QUEUE_DIR, exist_ok=True)
            destino = os.path.join(QUEUE_DIR, f"auditoria_real_N0{self.indice}_{self.fecha_hora}.json")
            payload = {
                "ticket": self.ticket_ref,
                "equipo": self.tipo,
                "ip": self.ip,
                "fecha": datetime.now().isoformat(timespec="seconds"),
                "telemetria_real": self.datos_crudos_real,
            }
            with open(destino, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
            print(f"    [+] Telemetría real encolada para Gemini al volver internet: {destino}")
        except OSError as e:
            debug_log(f"No se pudo guardar en queue/: {e}", "WARN")

    def generar_qr(self):
        if qrcode is None:
            return None
        try:
            datos_qr = {
                "Ticket": self.ticket_ref,
                "Equipo": self.tipo[:24],
                "IP": self.ip,
                "Modo": "REAL" if self.es_real else "ESTANDAR"
            }
            qr = qrcode.make(json.dumps(datos_qr)).convert("RGB")
            qr.save(self.qr_filename)
            return self.qr_filename if os.path.exists(self.qr_filename) else None
        except Exception as e:
            print(f"    [-] Advertencia generando QR para {self.tipo}: {e}")
            return None

    def generar_grafico_nodo(self):
        if not HAS_MATPLOTLIB:
            return None

        try:
            plt.close('all')
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.5, 2.85))
            fig.patch.set_facecolor('#F8FAFC')

            if self.id_grafico == "dron_real":
                bat_val = self.datos_grafico.get("bat", 0)
                tmin = self.datos_grafico.get("temp_min", 0)
                tmax = self.datos_grafico.get("temp_max", 0)

                color_bat = '#059669' if bat_val >= 50 else ('#D97706' if bat_val >= 25 else '#DC2626')
                ax1.bar(['Batería Real', 'Mínimo Seguro'], [bat_val, 20], color=[color_bat, '#64748B'], width=0.4)
                ax1.set_title('Batería Real DJI Tello (%)', fontsize=8.5, fontweight='bold', color='#003366')
                ax1.set_ylabel('Carga (%)', fontsize=8)
                ax1.set_ylim(0, 115)
                ax1.axhline(20, color='#DC2626', linestyle=':', linewidth=1.2, label='Umbral 20%')
                ax1.legend(fontsize=7, loc='upper right')

                color_t = '#DC2626' if tmax >= 75 else ('#D97706' if tmax >= 65 else '#059669')
                ax2.bar(['Temp Mín', 'Temp Máx'], [tmin, tmax], color=['#003366', color_t], width=0.4)
                ax2.set_title('Temperatura Interna Real DJI Tello (°C)', fontsize=8.5, fontweight='bold', color='#990000')
                ax2.set_ylabel('Temp (°C)', fontsize=8)
                ax2.set_ylim(0, 100)
                ax2.axhline(75, color='black', linestyle=':', linewidth=1.2, label='Máx Seguro (75°C)')
                ax2.legend(fontsize=7, loc='upper right')

            elif self.id_grafico == "dron":
                fases = ['Inicio Lote', 'Pasada 1', 'Pasada 2', 'Fin Lote']
                ax1.plot(fases, [3.9, 3.8, 3.4, 3.1], marker='o', color='#003366', linewidth=2.2, label='Caudal (L/min)')
                ax1.set_title('Caudal Bomba Pulverización (L/min)', fontsize=8.5, fontweight='bold', color='#003366')
                ax1.set_ylabel('Flujo (L/min)', fontsize=8)
                ax1.set_ylim(0, 5.0)
                ax1.axhline(3.8, color='#059669', linestyle='--', linewidth=1, label='Nominal (3.8 L/m)')
                ax1.legend(fontsize=7, loc='lower left')

                motores = ['ESC M1', 'ESC M2', 'ESC M3', 'ESC M4']
                colores_esc = ['#059669', '#DC2626', '#D97706', '#059669']
                ax2.bar(motores, [68, 82, 73, 69], color=colores_esc, width=0.42)
                ax2.set_title('Temperatura Variadores ESC Propulsión (°C)', fontsize=8.5, fontweight='bold', color='#990000')
                ax2.set_ylabel('Temp (°C)', fontsize=8)
                ax2.set_ylim(0, 100)
                ax2.axhline(75, color='black', linestyle=':', linewidth=1.2, label='Máx Seguro (75°C)')
                ax2.legend(fontsize=7, loc='upper right')

            elif self.id_grafico == "sonda":
                horas = ['00:00', '04:00', '08:00', 'Actual']
                ax1.plot(horas, [28.5, 26.8, 25.2, 24.5], marker='s', color='#059669', linewidth=2.2, label='Humedad Suelo')
                ax1.set_title('Humedad Volumétrica Suelo Olivar (%)', fontsize=8.5, fontweight='bold', color='#059669')
                ax1.set_ylabel('Humedad (%)', fontsize=8)
                ax1.set_ylim(10, 45)
                ax1.axhline(20, color='#DC2626', linestyle=':', linewidth=1, label='Umbral Riego (20%)')
                ax1.legend(fontsize=7, loc='upper right')

                ax2.bar(horas, [0.8, 2.4, 5.1, 8.2], color='#B91C1C', width=0.4)
                ax2.set_title('Pérdida Paquetes MQTT por Atenuación (%)', fontsize=8.5, fontweight='bold', color='#990000')
                ax2.set_ylabel('Packet Loss (%)', fontsize=8)
                ax2.set_ylim(0, 14)

            elif self.id_grafico == "portatil":
                ax1.bar(['Diseño (57 Wh)', 'Actual (33 Wh)'], [100, 58], color=['#003366', '#D97706'], width=0.4)
                ax1.set_title('Capacidad Celdas Li-Ion (Reporte ACPI)', fontsize=8.5, fontweight='bold', color='#003366')
                ax1.set_ylabel('Salud (%)', fontsize=8)
                ax1.set_ylim(0, 115)

                tiempos = ['Arranque PXE', 'Clonado', 'Post-Sysprep', 'Reposo']
                ax2.plot(tiempos, [52, 64, 55, 45], marker='o', color='#059669', linewidth=2.2)
                ax2.set_title('Curva Térmica CPU AMD Ryzen PRO (°C)', fontsize=8.5, fontweight='bold', color='#059669')
                ax2.set_ylabel('Temp (°C)', fontsize=8)
                ax2.set_ylim(20, 90)

            elif self.id_grafico == "estacion":
                fases_pxe = ['TFTP Boot', 'Particionado', 'Bloques NVMe', 'Verificación']
                ax1.plot(fases_pxe, [0.4, 1.8, 2.45, 2.5], marker='o', color='#003366', linewidth=2.2)
                ax1.set_title('Rendimiento Clonado PXE Multicast (Gbps)', fontsize=8.5, fontweight='bold', color='#003366')
                ax1.set_ylabel('Throughput (Gbps)', fontsize=8)
                ax1.set_ylim(0, 3.0)

                ax2.bar(['S.M.A.R.T NVMe', 'Memtest86+', 'Integridad FS'], [100, 100, 100], color='#059669', width=0.4)
                ax2.set_title('Auditoría Física Post-Despliegue (%)', fontsize=8.5, fontweight='bold', color='#059669')
                ax2.set_ylabel('Superado (%)', fontsize=8)
                ax2.set_ylim(0, 115)

            elif self.id_grafico == "servidor_real":
                lat_map = self.datos_grafico.get("latencias", {})
                etiquetas = list(lat_map.keys())
                valores = list(lat_map.values())
                ax1.bar(etiquetas, valores, color='#003366', width=0.4)
                ax1.set_title('Latencia Real TCP Servicios FOG (ms)', fontsize=8.5, fontweight='bold', color='#003366')
                ax1.set_ylabel('Latencia (ms)', fontsize=8)
                ax1.set_ylim(0, max(5.0, max(valores) * 1.4))

                metricas_srv = ['Puertos OK', 'Uso LVM', 'Límite SLA']
                ax2.bar(metricas_srv, [len(lat_map) / 3 * 100, 15, 100], color=['#059669', '#003366', '#64748B'], width=0.4)
                ax2.set_title('Disponibilidad Real VM-1 & LVM (%)', fontsize=8.5, fontweight='bold', color='#059669')
                ax2.set_ylabel('Porcentaje (%)', fontsize=8)
                ax2.set_ylim(0, 115)

            else:
                servicios = ['KEA-DHCP4', 'TFTPD-HPA', 'NFSv4 FOG', 'APACHE2']
                ax1.bar(servicios, [0.4, 0.8, 1.1, 0.3], color='#003366', width=0.4)
                ax1.set_title('Tiempo Respuesta Servicios Core (ms)', fontsize=8.5, fontweight='bold', color='#003366')
                ax1.set_ylabel('Latencia (ms)', fontsize=8)
                ax1.set_ylim(0, 2.5)

                metricas_srv = ['CPU Load', 'Uso RAM', 'I/O Disco', 'Uso LVM']
                colores_srv = ['#059669', '#003366', '#059669', '#059669']
                ax2.bar(metricas_srv, [14, 38, 11, 15], color=colores_srv, width=0.4)
                ax2.set_title('Métricas Producción VM-1 & LVM (%)', fontsize=8.5, fontweight='bold', color='#059669')
                ax2.set_ylabel('Porcentaje (%)', fontsize=8)
                ax2.set_ylim(0, 115)

            elem_ax1 = len(ax1.lines) + len(ax1.patches)
            elem_ax2 = len(ax2.lines) + len(ax2.patches)
            if elem_ax1 == 0 or elem_ax2 == 0:
                debug_log(f"Alerta de gráfico vacío en {self.tipo}", "ERROR")
            else:
                debug_log(f"Gráfico validado ({self.id_grafico}): {elem_ax1} series en ax1, {elem_ax2} en ax2.", "INFO")

            ax1.tick_params(axis='x', labelsize=7.2)
            ax2.tick_params(axis='x', labelsize=7.2)
            ax1.grid(True, linestyle='--', alpha=0.6)
            ax2.grid(True, linestyle='--', alpha=0.6)

            plt.tight_layout()
            plt.savefig(self.chart_filename, dpi=150)
            plt.close(fig)
            return self.chart_filename if os.path.exists(self.chart_filename) else None
        except Exception as e:
            print(f"    [-] Advertencia generando gráfico para {self.tipo}: {e}")
            return None

    def verificar_inventario(self):
        if not self.repuestos_necesarios:
            return "- No se requiere sustitución de componentes físicos. Equipo validado en producción."
        resultado_inventario = []
        for pieza in self.repuestos_necesarios:
            disponible = INVENTARIO_CASTINNOVA.get(pieza, False)
            estado = "EN STOCK (Almacén CADE Jaén)" if disponible else "SOLICITADO A PROVEEDOR MAYORISTA"
            resultado_inventario.append(f"- {pieza}: {estado}")
        return "\n".join(resultado_inventario)

    def _vuelo_simulado(self):
        print(f"    [Agro-Telemetry] Descargando logs de vuelo, caudalímetro y cámara NDVI de {self.ip}...")
        time.sleep(0.5)
        print("    [Agro-Telemetry] [!] ALERTA: Sobrecalentamiento en ESC #2 (82°C) y caída de presión en Boquilla #3.")

    def consultar_gemini_api(self):
        if HAS_GENAI and GEMINI_API_KEY:
            print("    [IA Cloud] Consultando motor Gemini API (google-genai)...")
            try:
                client = genai.Client(api_key=GEMINI_API_KEY)
                resumen_nodo = f"Equipo: {self.tipo} | IP: {self.ip} | SO/Firmware: {self.firmware_os} | Métricas: {json.dumps(self.detalles_extra, ensure_ascii=False)}"
                prompt = (
                    "Contexto temporal: Diciembre de 2026 (Ubuntu Server 26.04 LTS es versión actual en producción, NO cuestiones la fecha ni el SO). "
                    "Actúa como Técnico de Sistemas e IoT Agrícola en CastInnova Informática (Jaén). "
                    "Redacta un diagnóstico técnico breve y preciso de exactamente 3 líneas (empezando cada línea con '- ', texto plano sin asteriscos ni markdown) "
                    "analizando los parámetros técnicos específicos de este equipo:\n"
                    f"{resumen_nodo}"
                )

                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt
                )
                if response and response.text:
                    self.ai_source = "AUDITORÍA ASISTIDA POR IA - GEMINI 3.5 FLASH-LITE"
                    self.ai_diagnosis_result = response.text.strip()
                    print("    [IA Cloud] ¡Diagnóstico técnico recibido desde Gemini Cloud!")
                    return
            except Exception as e:
                debug_log(f"Fallo consultando Gemini API: {e}", "WARN")
                print("    [IA Local] Sin conexión o cuota agotada. Aplicando diagnóstico técnico local...")
                self._encolar_si_offline()
        else:
            print("    [Motor Local] Aplicando reglas de auditoría técnica CastInnova...")
            self._encolar_si_offline()
            time.sleep(0.2)

    def generar_csv(self):
        try:
            with open(self.csv_filename, mode='w', newline='', encoding='utf-8-sig') as file:
                writer = csv.writer(file)
                writer.writerow(['Ticket', 'Fecha_Hora', 'Modo', 'Nodo', 'IP', 'MAC', 'SO_Firmware', 'Fuente_Auditoria', 'Diagnostico_Tecnico'])
                writer.writerow([
                    self.ticket_ref,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "REAL" if self.es_real else "ESTANDAR",
                    self.tipo,
                    self.ip,
                    self.mac,
                    self.firmware_os,
                    self.ai_source,
                    self.ai_diagnosis_result.replace('\n', ' | ')
                ])
            print(f"    [+] Registro CSV exportado: {self.csv_filename}")
        except Exception as e:
            print(f"    [-] Error al generar CSV para {self.tipo}: {e}")

    def generar_pdf(self):
        if self.reporte_generado:
            return False
        self.reporte_generado = True

        ruta_qr = self.generar_qr()
        ruta_grafico = self.generar_grafico_nodo()

        try:
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=10)
            pdf.add_page()

            tiene_logo = False
            ruta_logo = localizar_logo()
            if ruta_logo:
                try:
                    pdf.image(ruta_logo, x=10, y=8, w=22)
                    tiene_logo = True
                except Exception as e:
                    print(f"    [-] Advertencia insertando logo: {e}")

            offset_x = 36 if tiene_logo else 10
            pdf.set_x(offset_x)
            pdf.set_font('Arial', 'B', 11.5)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 6, self._limpiar_texto_pdf('CASTINNOVA INFORMÁTICA - SISTEMAS, REDES Y AGRO-IOT'), 0, 1, 'C')

            pdf.set_x(offset_x)
            pdf.set_font('Arial', 'I', 8.2)
            pdf.set_text_color(80, 80, 80)
            pdf.cell(0, 4.5, self._limpiar_texto_pdf('Plataforma de Despliegue PXE, Mantenimiento Preventivo y Diagnóstico Asistido por IA'), 0, 1, 'C')

            pdf.set_x(offset_x)
            pdf.cell(0, 4.5, self._limpiar_texto_pdf(f'Técnico Responsable: Mohamed Moussa  |  Ref: {self.ticket_ref}  |  Fecha: {datetime.now().strftime("%d/%m/%Y %H:%M")}'), 0, 1, 'C')
            pdf.ln(3)

            pdf.set_font('Arial', 'B', 9.5)
            pdf.set_text_color(255, 255, 255)
            pdf.set_fill_color(0, 51, 102)
            pdf.cell(0, 6.5, self._limpiar_texto_pdf(f' INFORME DE AUDITORÍA TÉCNICA ({self.indice}/5): {self.tipo.upper()} '), 0, 1, 'C', fill=True)
            pdf.ln(2.5)

            pdf.set_font('Arial', 'B', 8.8)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 5, self._limpiar_texto_pdf(self.sec1_titulo), 0, 1)

            pdf.set_font('Arial', '', 7.6)
            pdf.set_text_color(0, 0, 0)
            pdf.set_fill_color(240, 244, 248)

            pares_datos = [
                (f"Dirección IP: {self.ip}", f"Dirección MAC: {self.mac}"),
                (f"SO / Firmware: {self.firmware_os}", f"Clasificación: {self.tipo}")
            ]

            items_extra = list(self.detalles_extra.items())
            for i in range(0, len(items_extra), 2):
                k1, v1 = items_extra[i]
                col1 = f"{k1}: {v1}"
                if i + 1 < len(items_extra):
                    k2, v2 = items_extra[i + 1]
                    col2 = f"{k2}: {v2}"
                else:
                    col2 = "Estado de Red: Verificado (Enlace Activo)"
                pares_datos.append((col1, col2))

            for col1, col2 in pares_datos:
                pdf.cell(95, 5, self._limpiar_texto_pdf(f" {col1[:60]}"), 1, 0, 'L', fill=True)
                pdf.cell(95, 5, self._limpiar_texto_pdf(f" {col2[:60]}"), 1, 1, 'L', fill=True)
            pdf.ln(2.5)

            if ruta_grafico and os.path.exists(ruta_grafico):
                try:
                    pdf.set_font('Arial', 'B', 8.8)
                    pdf.set_text_color(0, 51, 102)
                    pdf.cell(0, 5, self._limpiar_texto_pdf(self.sec2_titulo), 0, 1)
                    pdf.image(ruta_grafico, x=12, y=pdf.get_y() + 1, w=185)
                    pdf.ln(56)
                except Exception as e:
                    print(f"    [-] Advertencia insertando gráfico: {e}")
                finally:
                    try:
                        os.remove(ruta_grafico)
                    except Exception:
                        pass

            pdf.set_font('Arial', 'B', 8.8)
            pdf.set_text_color(153, 0, 0)
            pdf.cell(0, 5, self._limpiar_texto_pdf(f'3. DICTAMEN TÉCNICO ({self.ai_source})'), 0, 1)
            pdf.set_font('Arial', '', 8)
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(0, 4.2, self._limpiar_texto_pdf(self.ai_diagnosis_result))
            pdf.ln(2)

            pdf.set_font('Arial', 'B', 8.8)
            pdf.set_text_color(0, 102, 51)
            pdf.cell(0, 5, self._limpiar_texto_pdf('4. PROTOCOLO DE INTERVENCIÓN Y MANTENIMIENTO'), 0, 1)
            pdf.set_font('Arial', '', 8)
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(0, 4.2, self._limpiar_texto_pdf(self.ai_recommended_fix))
            pdf.ln(2)

            pdf.set_font('Arial', 'B', 8.8)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 5, self._limpiar_texto_pdf('5. GESTIÓN DE REPUESTOS Y STOCK (TALLER CASTINNOVA - CADE JAÉN)'), 0, 1)
            pdf.set_font('Arial', '', 8)
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(155, 4.2, self._limpiar_texto_pdf(self.verificar_inventario()))

            if ruta_qr and os.path.exists(ruta_qr):
                try:
                    pdf.image(ruta_qr, x=168, y=246, w=25)
                except Exception as e:
                    print(f"    [-] Advertencia insertando QR: {e}")
                finally:
                    try:
                        os.remove(ruta_qr)
                    except Exception:
                        pass

            pdf.output(self.pdf_filename)
            print(f"    [+] Reporte PDF ({self.indice}/5) exportado: {self.pdf_filename}")
            return True
        except Exception as e:
            print(f"    [-] ERROR al generar PDF para {self.tipo}: {e}")
            return False

    def simular_diagnostico(self):
        modo_txt = "HARDWARE REAL" if self.es_real else "PERFIL ESTÁNDAR"
        print(f"\n[Nodo {self.indice}/5] [{modo_txt}] Auditando: {self.tipo} ({self.ip} | MAC: {self.mac})...")

        if self.id_grafico == "dron":
            hilo_vuelo = threading.Thread(target=self._vuelo_simulado)
            hilo_vuelo.start()
            hilo_vuelo.join(timeout=3.0)

        self.consultar_gemini_api()
        self.generar_csv()
        return self.generar_pdf()


if __name__ == "__main__":
    print("=======================================================================")
    print(" CASTINNOVA INFORMÁTICA: AUDITORÍA DE INFRAESTRUCTURA E IA")
    print("=======================================================================")

    print("[*] Buscando hardware real en red (DJI Tello 192.168.10.1 / FOG 192.168.1.10)...")
    datos_tello_real = sondear_tello_real()
    if datos_tello_real:
        print(
            f"    [+] DJI Tello REAL detectado (Batería: {datos_tello_real['bateria']}% | "
            f"Temp: {datos_tello_real['temp_min']}-{datos_tello_real['temp_max']}°C | "
            f"IMU P/R/Y: {datos_tello_real['pitch']}/{datos_tello_real['roll']}/{datos_tello_real['yaw']})."
        )
        nodo_1 = construir_perfil_tello_real(datos_tello_real)
    else:
        print("    [-] Sin dron físico conectado en 192.168.10.1. Cargando perfil estándar (Nodo 1).")
        nodo_1 = {
            "id_grafico": "dron",
            "tipo": "Dron Agrícola Pulverización",
            "ip": "192.168.1.211",
            "mac": "60:60:1F:A3:B2:C1",
            "os": "DJI Agras Flight Core v04.02",
            "sec1_titulo": "1. TELEMETRÍA DE VUELO, PROPULSIÓN Y SISTEMA DE PULVERIZACIÓN AGRÍCOLA",
            "sec2_titulo": "2. CURVA DE CAUDAL DE FUMIGACIÓN Y TEMPERATURA EN VARIADORES (ESC)",
            "extra": {
                "Modelo y Matrícula": "DJI Agras T20 (SN: 1581F4RG98A)",
                "Variadores Propulsión": "ESC #2 a 82°C (Alerta por polvo)",
                "Sistema Pulverización": "Bomba 3.1 L/min (Boquilla #3 -15%)",
                "Cámara Multiespectral": "Sensor NDVI Calibrado (Olivar OK)",
                "Guiado y Altimetría": "RTK FIX (1.5 cm) | Radar 2.5 m",
                "Batería Inteligente": "Salud 85% (120 Ciclos) | 51.8V"
            },
            "diagnostico_base": (
                "- PROPULSIÓN Y ESC: Sobrecalentamiento crítico en variador ESC #2 (82°C) por acumulación de polvo agrícola.\n"
                "- SISTEMA DE PULVERIZACIÓN: Pérdida de caudal del 15% en Boquilla #3 (caída a 3.1 L/min). Bomba principal estable.\n"
                "- AGRICULTURA DE PRECISIÓN: Cámara multiespectral NDVI, radar milimétrico de terreno y posicionamiento RTK (1.5 cm) OK."
            ),
            "plan_mantenimiento": (
                "- Desmontar carcasa del brazo M2, limpiar disipador y aplicar pasta térmica K5 Pro en MOSFETs del ESC #2.\n"
                "- Limpiar filtro de línea por ultrasonidos y reemplazar boquilla agrícola #3 y juego de hélices con microfisuras."
            ),
            "repuestos": ["Pasta térmica K5 Pro", "Boquillas TeeJet / Hélices Agras"]
        }

    latencias_fog = sondear_servidor_fog()
    if latencias_fog:
        resumen_lat = ", ".join([f"{k}: {v} ms" for k, v in latencias_fog.items()])
        print(f"    [+] Servidor FOG REAL detectado en 192.168.1.10 ({resumen_lat}).")
        nodo_5 = {
            "id_grafico": "servidor_real",
            "es_real": True,
            "datos_grafico": {"latencias": latencias_fog},
            "datos_crudos_real": {"ip": "192.168.1.10", "latencias_tcp_ms": latencias_fog},
            "tipo": "Servidor Core Producción (En Vivo)",
            "ip": "192.168.1.10",
            "mac": "90:1B:0E:5B:31:A1",
            "os": "Ubuntu Server 26.04 LTS",
            "sec1_titulo": "1. AUDITORÍA EN VIVO VM1-CI-SRV-PXE01 Y SERVICIOS FOG 1.8.0",
            "sec2_titulo": "2. LATENCIA TCP REAL MEDIDA Y DISPONIBILIDAD DEL SERVIDOR",
            "extra": {
                "Modo de Auditoría": "SERVIDOR REAL DETECTADO (Sonda TCP)",
                "Latencias Medias": resumen_lat[:58],
                "Almacenamiento": "LVM 47 GB (VM1-CI-SRV-PXE01)",
                "Servicios Activos": "kea-dhcp4, tftpd-hpa, vsftpd, apache2",
                "Enlace Troncal": "2.5GBase-T -> Switch SICSOLINK",
                "Política Backups": "Snapshots Hyper-V + Disk2 preparado"
            },
            "diagnostico_base": (
                f"- CONECTIVIDAD REAL VERIFICADA: Respuesta TCP activa en 192.168.1.10 ({resumen_lat}).\n"
                "- SERVICIOS PXE/FOG: Puertos de gestión y transferencia operativos en red aislada.\n"
                "- ESTADO GENERAL: Servidor VM1-CI-SRV-PXE01 listo para despliegue PXE."
            ),
            "plan_mantenimiento": (
                "- Mantener política de snapshots en Hyper-V, revisión periódica de espacio en /images y rotación de logs."
            ),
            "repuestos": []
        }
    else:
        print("    [-] Servidor FOG 192.168.1.10 no accesible en esta red. Cargando perfil estándar (Nodo 5).")
        nodo_5 = {
            "id_grafico": "servidor",
            "tipo": "Servidor Core Producción",
            "ip": "192.168.1.10",
            "mac": "90:1B:0E:5B:31:A1",
            "os": "Ubuntu Server 26.04 LTS",
            "sec1_titulo": "1. ESTADO DE LA VM HYPER-V, ALMACENAMIENTO LVM Y SERVICIOS PXE",
            "sec2_titulo": "2. LATENCIA DE SERVICIOS CORE (KEA/TFTP/NFS) Y CARGA DE PRODUCCIÓN",
            "extra": {
                "Arquitectura Host": "Hyper-V VM-1 (4 GB RAM / Gen 2)",
                "Almacenamiento": "LVM 47 GB (33.95 GiB libres en FOG)",
                "Servicios Activos": "kea-dhcp4, tftpd-hpa, vsftpd, apache2",
                "Carga del Sistema": "Load Avg: 0.21, 0.30, 0.25 (Estable)",
                "Enlace Troncal": "2.5GBase-T -> Switch SICSOLINK",
                "Política Backups": "Snapshots Hyper-V + Disk2 preparado"
            },
            "diagnostico_base": (
                "- ALMACENAMIENTO LVM: Volumen raíz ampliado a 47 GB con 33.95 GiB libres en FOG y segundo disco virtual listo en Hyper-V.\n"
                "- SERVICIOS PXE: kea-dhcp4-server, tftpd-hpa, vsftpd y apache2 activos respondiendo en <1.1 ms.\n"
                "- VIRTUALIZACIÓN Y RED: VM-1 en Hyper-V con carga baja (Load Avg: 0.21) y enlace 2.5GBase-T en red aislada."
            ),
            "plan_mantenimiento": (
                "- Mantener política de snapshots en Hyper-V, revisión periódica de espacio en /images y rotación de logs."
            ),
            "repuestos": []
        }

    dispositivos = [
        nodo_1,
        {
            "id_grafico": "sonda",
            "tipo": "Nodo IoT Sonda de Olivar",
            "ip": "192.168.1.212",
            "mac": "A4:CF:12:8B:7C:6D",
            "os": "FreeRTOS v10.5 (ESP32-WROOM)",
            "sec1_titulo": "1. PARÁMETROS EDAFOLÓGICOS (SUELO), ENERGÍA SOLAR Y ENLACE RF",
            "sec2_titulo": "2. HUMEDAD VOLUMÉTRICA DEL SUELO Y PÉRDIDA DE PAQUETES MQTT",
            "extra": {
                "Modelo de Sonda": "CastInnova SmartAgro Probe V2",
                "Humedad y Temp Suelo": "24.5% Vol | 16.8°C (Zona Raíz)",
                "Conductividad (EC)": "1.4 dS/m | pH Suelo: 7.2 (Óptimo)",
                "Enlace Inalámbrico": "RSSI -65 dBm (8.2% Packet Loss)",
                "Alimentación Solar": "Panel 5W OK | LiFePO4 3.3V (92%)",
                "Uptime y Coordenadas": "45d 12h | 37.7812 N, -3.7855 W"
            },
            "diagnostico_base": (
                "- SONDA EDAFOLÓGICA (OLIVAR): Lecturas coherentes de humedad (24.5%) y conductividad eléctrica (1.4 dS/m).\n"
                "- COMUNICACIONES RF / MQTT: Atenuación severa (-65 dBm) con 8.2% de pérdida de paquetes hacia el broker central.\n"
                "- INSPECCIÓN DE NODO: Sulfatación por humedad ambiental detectada en el conector de antena U.FL del ESP32."
            ),
            "plan_mantenimiento": (
                "- Sustituir módulo transceptor ESP32-WROOM, instalar antena direccional de 8dBi hacia el repetidor de la finca y sellar caja IP67."
            ),
            "repuestos": ["Módulo ESP32-WROOM-32U (Conector U.FL)", "Antena Direccional 8dBi (Wi-Fi / LoRa)"]
        },
        {
            "id_grafico": "portatil",
            "tipo": "Portátil Corporativo Cliente",
            "ip": "192.168.1.203",
            "mac": "F8:E4:3B:2A:1C:7D",
            "os": "Windows 11 Pro 24H2 (Imagen PXE)",
            "sec1_titulo": "1. AUDITORÍA DE HARDWARE, DESPLIEGUE PXE Y SUBSISTEMA DE ENERGÍA ACPI",
            "sec2_titulo": "2. DEGRADACIÓN DE CELDAS Li-Ion Y PERFIL TÉRMICO DE PROCESADOR",
            "extra": {
                "Equipo y Procesador": "Lenovo ThinkPad T14s (Ryzen PRO)",
                "Estado Clonado PXE": "Imagen Corporativa OK (2.5 Gbps)",
                "Reporte Batería ACPI": "Salud 58% (33.1 Wh de 57.0 Wh)",
                "Ciclos de Carga": "410 Ciclos (Reemplazo requerido)",
                "Temperatura y Cooler": "CPU 45°C en reposo | Fan 2100 RPM",
                "Almacenamiento NVMe": "512 GB Gen4 (S.M.A.R.T. 99% OK)"
            },
            "diagnostico_base": (
                "- APROVISIONAMIENTO PXE: Imagen corporativa Windows 11 Pro desplegada por red y unida al dominio sin errores.\n"
                "- AUDITORÍA ACPI DE BATERÍA: Capacidad máxima retenida de 33.1 Wh sobre 57.0 Wh nominales (58% de salud - desgaste severo).\n"
                "- RENDIMIENTO TÉRMICO: CPU AMD Ryzen PRO operando a 45°C en reposo; ventilación interna limpia."
            ),
            "plan_mantenimiento": (
                "- Sustituir batería interna OEM (57Wh) en el taller antes de la entrega al cliente y recalibrar controlador de carga."
            ),
            "repuestos": ["Batería OEM Lenovo ThinkPad (57Wh)"]
        },
        {
            "id_grafico": "estacion",
            "tipo": "Estación de Trabajo FOG",
            "ip": "192.168.1.201",
            "mac": "00:1A:2B:3C:4D:5E",
            "os": "Ubuntu Server 26.04 LTS",
            "sec1_titulo": "1. AUDITORÍA POST-CLONADO (FOG PXE), MEMORIA RAM Y SALUD S.M.A.R.T.",
            "sec2_titulo": "2. TASA DE TRANSFERENCIA MULTICAST 2.5GbE Y VERIFICACIÓN DE COMPONENTES",
            "extra": {
                "Modelo de Estación": "HP ProDesk 600 G6 Microtower",
                "Auditoría S.M.A.R.T.": "NVMe 100% OK (0 Sectores Malos)",
                "Memoria del Sistema": "16 GB DDR4-3200 (Memtest86+ OK)",
                "Velocidad Despliegue": "Clonado completado en 3m 12s",
                "Interfaz de Red": "RTL8125 2.5GbE (Full-Duplex OK)",
                "Ubicación Física": "Bancada de Pruebas (CADE Jaén)"
            },
            "diagnostico_base": (
                "- DESPLIEGUE MASIVO FOG: Clonación NVMe completada a 2.45 Gbps sobre enlace troncal 2.5GbE sin retransmisiones.\n"
                "- SALUD DE ALMACENAMIENTO: Atributos S.M.A.R.T. al 100% (0 sectores reasignados, temperatura NVMe 36°C).\n"
                "- MEMORIA Y SISTEMA: 16 GB DDR4 verificados sin errores de paridad; Ubuntu Server 26.04 LTS listo para producción."
            ),
            "plan_mantenimiento": (
                "- Equipo certificado tras clonación PXE. Programar limpieza preventiva anual de filtros de chasis."
            ),
            "repuestos": []
        },
        nodo_5
    ]

    exitosos = 0
    try:
        for idx, d in enumerate(dispositivos, start=1):
            try:
                sistema = CastInnovaDiagnostics(d, indice_nodo=idx)
                if sistema.simular_diagnostico():
                    exitosos += 1
            except Exception as e:
                print(f"[-] ERROR CONTROLADO al procesar el nodo {idx}. Detalles: {e}")
                continue
        print(f"\n=== Auditoría Global Finalizada: {exitosos}/5 Reportes Empresariales Generados ===")
    except KeyboardInterrupt:
        print("\n[!] Demo interrumpida manualmente por el usuario (Ctrl+C). Saliendo de forma segura...")