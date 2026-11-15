import socket
import time
import sys
import csv
import os
import json
import threading
import traceback
import logging
from datetime import datetime

# ==============================================================================
# إعداد مكتشف الأخطاء المعزول (يكتم جميع المكتبات الخارجية ويعرض فحص CastInnova فقط)
# ==============================================================================
MODO_DEBUG = False

# 1. قفل جميع سجلات المكتبات الخارجية (httpcore, ssl, matplotlib) على مستوى ERROR فقط
logging.basicConfig(level=logging.ERROR)

# 2. إنشاء مسجل خاص بنظام CastInnova وحده
logger_castinnova = logging.getLogger("CastInnova")
logger_castinnova.setLevel(logging.DEBUG if MODO_DEBUG else logging.INFO)
logger_castinnova.propagate = False

formato_log = logging.Formatter('[%(asctime)s] [%(levelname)s] %(message)s', datefmt='%H:%M:%S')

archivo_handler = logging.FileHandler("CastInnova_Debug.log", mode='w', encoding='utf-8')
archivo_handler.setFormatter(formato_log)
consola_handler = logging.StreamHandler(sys.stdout)
consola_handler.setFormatter(formato_log)

logger_castinnova.addHandler(archivo_handler)
logger_castinnova.addHandler(consola_handler)

def debug_log(mensaje, nivel="INFO"):
    if nivel == "DEBUG" and MODO_DEBUG:
        logger_castinnova.debug(f"🔍 [DEBUG] {mensaje}")
    elif nivel == "WARN":
        logger_castinnova.warning(f"⚠️ [ADVERTENCIA] {mensaje}")
    elif nivel == "ERROR":
        logger_castinnova.error(f"❌ [ERROR DETECTADO] {mensaje}")
    else:
        logger_castinnova.info(f"✅ [OK] {mensaje}")

# 1. التحقق الآمن من المكتبات الأساسية والرسومية
try:
    from fpdf import FPDF
except ImportError:
    print("[!] ERROR CRÍTICO: Falta 'fpdf'. Instala con: pip install fpdf")
    sys.exit(1)

try:
    import qrcode
except ImportError:
    print("[!] ADVERTENCIA: Falta 'qrcode'. (pip install qrcode[pil])")
    qrcode = None

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

try:
    from google import genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

# ==============================================================================
# CASTINNOVA INFORMÁTICA - AUDITORÍA DE INFRAESTRUCTURA, SISTEMAS Y AGRO-IOT
# Presentación Técnica  / Proyecto ASIR - Autor: Mohamed Moussa
# ==============================================================================

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

INVENTARIO_CASTINNOVA = {
    "Pasta térmica K5 Pro": True,
    "Boquillas TeeJet / Hélices Agras": False,
    "Módulo ESP32-WROOM-32U (Conector U.FL)": False,
    "Antena Direccional 8dBi (Wi-Fi / LoRa)": True,
    "Batería OEM Lenovo ThinkPad (57Wh)": False,
    "SSD NVMe Enterprise 1TB (Reserva RAID)": True,
    "Switch SICSOLINK 2.5GbE": True
}

class CastInnovaDiagnostics:
    def __init__(self, datos_dispositivo, indice_nodo=1):
        if not isinstance(datos_dispositivo, dict):
            datos_dispositivo = {}

        self.indice = indice_nodo
        self.id_grafico = str(datos_dispositivo.get("id_grafico", f"nodo_{indice_nodo}"))
        self.tipo = str(datos_dispositivo.get("tipo", "Desconocido"))
        self.ip = str(datos_dispositivo.get("ip", "0.0.0.0"))
        self.mac = str(datos_dispositivo.get("mac", "00:00:00:00:00:00"))
        self.firmware_os = str(datos_dispositivo.get("os", "N/A"))
        
        self.sec1_titulo = str(datos_dispositivo.get("sec1_titulo", "1. IDENTIFICACIÓN TÉCNICA DEL NODO Y PARÁMETROS OPERATIVOS"))
        self.sec2_titulo = str(datos_dispositivo.get("sec2_titulo", "2. ANÁLISIS GRÁFICO DE RENDIMIENTO Y ESTABILIDAD"))
        
        extra_data = datos_dispositivo.get("extra", {})
        self.detalles_extra = extra_data if isinstance(extra_data, dict) else {}
        
        # قراءة التشخيص وخطة الصيانة وقطع الغيار مباشرة من تعريف الجهاز (مستحيل أن تظهر فارغة)
        self.ai_source = "MOTOR DE AUDITORÍA CASTINNOVA (REGLAS DE INGENIERÍA)"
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
        
        self.csv_filename = f"CastInnova_Datos_{self.indice}_{nombre_seguro}_{self.fecha_hora}.csv"
        self.pdf_filename = f"CastInnova_Reporte_{self.indice}_{nombre_seguro}_{self.fecha_hora}.pdf"
        self.qr_filename = f"QR_{self.ticket_ref}.png"
        self.chart_filename = f"Chart_{self.ticket_ref}.png"

    def _limpiar_texto_pdf(self, texto):
        if texto is None:
            return ""
        return str(texto).encode('latin-1', 'replace').decode('latin-1')

    def generar_qr(self):
        if qrcode is None:
            return
        try:
            datos_qr = {
                "Ticket": self.ticket_ref,
                "Equipo": self.tipo[:24],
                "IP": self.ip,
                "MAC": self.mac
            }
            qr = qrcode.make(json.dumps(datos_qr))
            qr.save(self.qr_filename)
        except Exception:
            pass

    def generar_grafico_nodo(self):
        """توليد المخططات الهندسية بالاعتماد المباشر على معرف العقدة id_grafico"""
        if not HAS_MATPLOTLIB:
            return None
            
        try:
            plt.close('all')
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.5, 2.85))
            fig.patch.set_facecolor('#F8FAFC')

            if self.id_grafico == "dron":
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

            else:
                servicios = ['DHCPD', 'TFTPD-HPA', 'NFSv4 FOG', 'DNS/IPAM']
                ax1.bar(servicios, [0.4, 0.8, 1.1, 0.3], color='#003366', width=0.4)
                ax1.set_title('Tiempo Respuesta Demonios Core (ms)', fontsize=8.5, fontweight='bold', color='#003366')
                ax1.set_ylabel('Latencia (ms)', fontsize=8)
                ax1.set_ylim(0, 2.5)
                
                metricas_srv = ['CPU Load', 'RAM ECC', 'I/O Disco', 'Sync RAID1']
                colores_srv = ['#059669', '#003366', '#059669', '#059669']
                ax2.bar(metricas_srv, [14, 38, 11, 100], color=colores_srv, width=0.4)
                ax2.set_title('Métricas Producción Host & RAID 1 (%)', fontsize=8.5, fontweight='bold', color='#059669')
                ax2.set_ylabel('Porcentaje (%)', fontsize=8)
                ax2.set_ylim(0, 115)
                
            elem_ax1 = len(ax1.lines) + len(ax1.patches)
            elem_ax2 = len(ax2.lines) + len(ax2.patches)
            if elem_ax1 == 0 or elem_ax2 == 0:
                debug_log(f"Alerta de gráfico vacío en {self.tipo}", "ERROR")
            else:
                debug_log(f"Gráfico validado ({self.id_grafico}): {elem_ax1} series en ax1, {elem_ax2} en ax2.", "DEBUG")

            ax1.tick_params(axis='x', labelsize=7.2)
            ax2.tick_params(axis='x', labelsize=7.2)
            ax1.grid(True, linestyle='--', alpha=0.6)
            ax2.grid(True, linestyle='--', alpha=0.6)

            plt.tight_layout()
            plt.savefig(self.chart_filename, dpi=150)
            plt.close(fig)
            return self.chart_filename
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
                resumen_nodo = f"Equipo: {self.tipo} | IP: {self.ip} | SO/Firmware: {self.firmware_os} | Métricas reales: {json.dumps(self.detalles_extra, ensure_ascii=False)}"
                prompt = (
                    "Contexto temporal: Noviembre de 2026 (Ubuntu Server 26.04 LTS es versión actual en producción, NO cuestiones la fecha ni el SO). "
                    "Actúa como Ingeniero Senior de Sistemas e IoT Agrícola en CastInnova Informática (Jaén). "
                    "Redacta un diagnóstico técnico muy realista y convincente de exactamente 3 líneas (empezando cada línea con '- ', texto plano sin asteriscos ni markdown) "
                    "analizando los parámetros técnicos específicos de este equipo:\n"
                    f"{resumen_nodo}"
                )
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt
                )
                if response and response.text:
                    self.ai_source = "AUDITORÍA ASISTIDA POR IA (GEMINI 2.5 FLASH)"
                    self.ai_diagnosis_result = response.text.strip()
                    print("    [IA Cloud] ¡Diagnóstico técnico recibido desde Gemini Cloud!")
                    return
            except Exception:
                print("    [IA Local] Sin conexión o cuota agotada. Aplicando diagnóstico de ingeniería local...")
        else:
            print("    [Motor Local] Aplicando reglas de auditoría técnica CastInnova...")
            time.sleep(0.2)

    def generar_csv(self):
        try:
            with open(self.csv_filename, mode='w', newline='', encoding='utf-8-sig') as file:
                writer = csv.writer(file)
                writer.writerow(['Ticket', 'Fecha_Hora', 'Nodo', 'IP', 'MAC', 'SO_Firmware', 'Fuente_Auditoria', 'Diagnostico_Tecnico'])
                writer.writerow([
                    self.ticket_ref,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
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
        
        self.generar_qr()
        ruta_grafico = self.generar_grafico_nodo()
        
        try:
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=10)
            pdf.add_page()
            
            tiene_logo = False
            if os.path.exists("logo_castinnova.png"):
                try:
                    pdf.image("logo_castinnova.png", x=10, y=8, w=22)
                    tiene_logo = True
                except Exception:
                    pass
                
            offset_x = 36 if tiene_logo else 10
            pdf.set_x(offset_x)
            pdf.set_font('Arial', 'B', 11.5)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 6, self._limpiar_texto_pdf('CASTINNOVA INFORMÁTICA - INGENIERÍA DE SISTEMAS, REDES Y AGRO-IOT'), 0, 1, 'C')
            
            pdf.set_x(offset_x)
            pdf.set_font('Arial', 'I', 8.2)
            pdf.set_text_color(80, 80, 80)
            pdf.cell(0, 4.5, self._limpiar_texto_pdf('Plataforma de Despliegue PXE, Mantenimiento Preventivo y Diagnóstico Asistido por IA'), 0, 1, 'C')
            
            pdf.set_x(offset_x)
            pdf.cell(0, 4.5, self._limpiar_texto_pdf(f'Ingeniero Responsable: Mohamed Moussa  |  Ref: {self.ticket_ref}  |  Fecha: {datetime.now().strftime("%d/%m/%Y %H:%M")}'), 0, 1, 'C')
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
                pdf.cell(95, 5, self._limpiar_texto_pdf(f" {col1[:56]}"), 1, 0, 'L', fill=True)
                pdf.cell(95, 5, self._limpiar_texto_pdf(f" {col2[:56]}"), 1, 1, 'L', fill=True)
            pdf.ln(2.5)
            
            if ruta_grafico and os.path.exists(ruta_grafico):
                pdf.set_font('Arial', 'B', 8.8)
                pdf.set_text_color(0, 51, 102)
                pdf.cell(0, 5, self._limpiar_texto_pdf(self.sec2_titulo), 0, 1)
                pdf.image(ruta_grafico, x=12, y=pdf.get_y() + 1, w=185)
                pdf.ln(56)
                try:
                    os.remove(ruta_grafico)
                except Exception:
                    pass
            
            pdf.set_font('Arial', 'B', 8.8)
            pdf.set_text_color(153, 0, 0)
            pdf.cell(0, 5, self._limpiar_texto_pdf(f'3. DICTAMEN TÉCNICO DE INGENIERÍA ({self.ai_source})'), 0, 1)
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
            
            if os.path.exists(self.qr_filename):
                try:
                    pdf.image(self.qr_filename, x=168, y=246, w=25)
                    os.remove(self.qr_filename)
                except Exception:
                    pass
            
            pdf.output(self.pdf_filename)
            print(f"    [+] Reporte PDF ({self.indice}/5) exportado: {self.pdf_filename}")
            return True
        except Exception as e:
            print(f"    [-] ERROR al generar PDF para {self.tipo}: {e}")
            return False

    def simular_diagnostico(self):
        print(f"\n[Nodo {self.indice}/5] Auditando: {self.tipo} ({self.ip} | MAC: {self.mac})...")
        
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
    
    dispositivos = [
        {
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
        },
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
        {
            "id_grafico": "servidor",
            "tipo": "Servidor Core Producción", 
            "ip": "192.168.1.10", 
            "mac": "90:1B:0E:5B:31:A1", 
            "os": "Ubuntu Server 26.04 LTS (Kernel 6.8)",
            "sec1_titulo": "1. ESTADO DEL CLÚSTER HYPER-V, MATRIZ RAID 1 Y DEMONIOS DE RED (SYSTEMD)",
            "sec2_titulo": "2. LATENCIA DE SERVICIOS CORE (DHCP/PXE/NFS) Y CARGA DE PRODUCCIÓN",
            "extra": {
                "Arquitectura Host": "Clúster Hyper-V (8 vCPU / 16GB RAM)",
                "Matriz de Discos": "mdadm RAID 1 (/dev/md0 Activo [UU])",
                "Demonios Activos": "isc-dhcp, tftpd-hpa, nfsd, fog-pxe",
                "Carga y Uptime": "Uptime 142d | Load Avg: 0.22, 0.18",
                "Enlace Troncal": "2.5GBase-T -> Switch SICSOLINK",
                "Política Backups": "Snapshots Hyper-V + Réplica Diaria"
            },
            "diagnostico_base": (
                "- ALMACENAMIENTO REDUNDANTE: Matriz mdadm RAID 1 (/dev/md0) activa y sincronizada al 100% [UU] sin degradación.\n"
                "- DEMONIOS DE PRODUCCIÓN: Servicios isc-dhcp-server, tftpd-hpa, nfs-kernel-server (FOG) e IPAM respondiendo en <1.1 ms.\n"
                "- VIRTUALIZACIÓN Y RED: Clúster Hyper-V con carga baja (Load Avg: 0.22) y troncal 2.5GBase-T operando en Full-Duplex."
            ),
            "plan_mantenimiento": (
                "- Mantener política automatizada de snapshots nocturnos, verificación semanal 'mdadm --detail' y rotación de logs."
            ),
            "repuestos": []
        }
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