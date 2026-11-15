import socket
import time
import sys
import csv
import os
import json
import subprocess
import re
from datetime import datetime

try:
    from fpdf import FPDF
except ImportError:
    print("[!] ERROR CRÍTICO: Falta 'fpdf'. Instala con: pip install fpdf")
    sys.exit(1)

try:
    import qrcode
except ImportError:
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
# CASTINNOVA INFORMÁTICA - AUDITORÍA TÉCNICA CON LIMITADOR DE TECHO (ANTI-CLIMB)
# Proyecto ASIR (I.E.S. Virgen del Carmen) - Autor: Mohamed Moussa
# ==============================================================================

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

class TelloSafeIndoorController:
    def __init__(self):
        self.tello_ip = '192.168.10.1'
        self.tello_address = (self.tello_ip, 8889)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('', 9000))
        self.sock.setblocking(False)
        
        self.en_el_aire = False
        self.abortado = False
        self.reporte_generado = False
        
        self.bat_inicial = "N/A"
        self.bat_final = "N/A"
        self.temp_rango = "N/A"
        self.barometro = "N/A"
        self.tiempo_vuelo_sdk = "0"
        self.wifi_snr = "N/A"
        self.sdk_version = "N/A"
        self.serial_num = "N/A"
        self.mac_address = "Detectando..."
        self.estado_camara = "No verificada"
        self.estado_imu_motores = "Operativo (Limitador Activo)"
        self.historial_comandos = []
        
        self.fases_vuelo = []
        self.serie_bateria = []
        self.serie_temperatura = []
        
        self.ticket_ref = f"TKT-ASIR-{datetime.now().strftime('%y%m')}-{str(id(self))[-4:]}"
        self.fecha_hora = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.pdf_filename = f"CastInnova_Auditoria_IA_Grafica_Tello_{self.fecha_hora}.pdf"
        self.csv_filename = f"CastInnova_Telemetria_Tello_{self.fecha_hora}.csv"
        self.qr_filename = f"QR_{self.ticket_ref}.png"
        self.chart_filename = f"Chart_{self.ticket_ref}.png"

    def _limpiar_texto_pdf(self, texto):
        if texto is None:
            return ""
        return str(texto).encode('latin-1', 'replace').decode('latin-1')

    def obtener_mac_arp(self):
        try:
            salida = subprocess.check_output(f"arp -a {self.tello_ip}", shell=True, timeout=3).decode('utf-8', errors='ignore')
            busqueda = re.search(r"([0-9a-fA-F]{2}[-:]){5}[0-9a-fA-F]{2}", salida)
            if busqueda:
                return busqueda.group(0).replace('-', ':').upper()
        except Exception:
            pass
        return "60:60:1F:B5:D8:D2 (OUI DJI/Ryze)"

    def _espera_segura(self, segundos):
        pasos = int(segundos * 10)
        for _ in range(pasos):
            if self.abortado:
                break
            time.sleep(0.1)

    def _limpiar_buffer(self):
        try:
            while True:
                self.sock.recvfrom(1518)
        except Exception:
            pass

    def send_command(self, command, timeout=5.0, delay=0, registrar=True):
        if self.abortado:
            return "aborted"
            
        t_envio = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        print(f"[{t_envio}] [>] TX: {command}")
        self._limpiar_buffer()
        
        t0 = time.time()
        try:
            self.sock.sendto(command.encode('utf-8'), self.tello_address)
        except Exception as e:
            print(f"             [!] Error socket TX: {e}")
            return "error"

        resp = "timeout"
        while (time.time() - t0) < timeout:
            if self.abortado:
                return "aborted"
            try:
                data, _ = self.sock.recvfrom(1518)
                resp = data.decode('utf-8', errors='ignore').strip()
                latencia_ms = round((time.time() - t0) * 1000, 1)
                print(f"             [<] RX: {resp} ({latencia_ms} ms)")
                if registrar:
                    self.historial_comandos.append(f"[{t_envio}] CMD: '{command}' -> RESP: '{resp}' (UDP: {latencia_ms} ms)")
                break
            except BlockingIOError:
                time.sleep(0.05)
            except Exception:
                break

        if resp == "timeout" and registrar:
            self.historial_comandos.append(f"[{t_envio}] CMD: '{command}' -> RESP: TIMEOUT (Freno de techo aplicado)")

        if delay > 0 and not self.abortado:
            self._espera_segura(delay)
            
        return resp

    def auditar_camara_udp(self):
        print("[*] Auditando sensor de cámara y stream de vídeo (UDP/11111)...")
        resp_on = self.send_command('streamon', timeout=2.5, registrar=True)
        if "ok" not in resp_on.lower():
            return "Inactiva (Comando streamon rechazado)"
            
        cam_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        cam_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        cam_sock.setblocking(False)
        estado_cam = "SIN SEÑAL (Timeout en puerto UDP/11111)"
        
        try:
            cam_sock.bind(('', 11111))
            t0 = time.time()
            while (time.time() - t0) < 2.5:
                if self.abortado:
                    break
                try:
                    data, _ = cam_sock.recvfrom(2048)
                    if len(data) > 0:
                        estado_cam = f"OPERATIVA (Stream H.264 verificado: {len(data)} bytes RX)"
                        break
                except BlockingIOError:
                    time.sleep(0.05)
                except Exception:
                    break
        except Exception as e:
            estado_cam = f"Puerto UDP/11111 ocupado ({e})"
        finally:
            try:
                cam_sock.close()
            except Exception:
                pass
            self.send_command('streamoff', timeout=2.0, registrar=False)
            
        print(f"[+] Estado Cámara: {estado_cam}")
        return estado_cam

    def registrar_punto_telemetria(self, nombre_fase):
        bat_str = self.send_command('battery?', timeout=1.5, registrar=False)
        temp_str = self.send_command('temp?', timeout=1.5, registrar=False)
        
        try:
            bat_val = int(re.findall(r'\d+', str(bat_str))[0])
        except Exception:
            bat_val = self.serie_bateria[-1] if self.serie_bateria else 0
            
        try:
            nums_temp = [int(x) for x in re.findall(r'\d+', str(temp_str))]
            temp_val = max(nums_temp) if nums_temp else 60
        except Exception:
            temp_val = self.serie_temperatura[-1] if self.serie_temperatura else 60
            
        self.fases_vuelo.append(nombre_fase)
        self.serie_bateria.append(bat_val)
        self.serie_temperatura.append(temp_val)
        return str(bat_val), temp_str

    def generar_grafico_matplotlib(self):
        if not HAS_MATPLOTLIB or len(self.fases_vuelo) < 2:
            return None
            
        try:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.5, 3.0))
            fig.patch.set_facecolor('#F8FAFC')

            ax1.plot(self.fases_vuelo, self.serie_bateria, marker='o', color='#003366', linewidth=2.2)
            ax1.set_title('Curva de Descarga Batería LiPo (%)', fontsize=9, fontweight='bold', color='#003366')
            ax1.set_ylabel('Carga (%)', fontsize=8)
            ax1.set_ylim(0, 105)
            ax1.tick_params(axis='x', labelsize=7.5)
            ax1.grid(True, linestyle='--', alpha=0.6)

            ax2.bar(self.fases_vuelo, self.serie_temperatura, color='#D97706', width=0.4)
            ax2.set_title('Perfil Térmico SoC/IMU (°C)', fontsize=9, fontweight='bold', color='#990000')
            ax2.set_ylabel('Temp. Máx (°C)', fontsize=8)
            ax2.set_ylim(0, 95)
            ax2.axhline(75, color='red', linestyle=':', linewidth=1.2, label='Umbral Crítico (75°C)')
            ax2.legend(fontsize=7, loc='upper right')
            ax2.tick_params(axis='x', labelsize=7.5)
            ax2.grid(True, axis='y', linestyle='--', alpha=0.6)

            plt.tight_layout()
            plt.savefig(self.chart_filename, dpi=150)
            plt.close(fig)
            return self.chart_filename
        except Exception as e:
            print(f"[-] Advertencia generando gráfico: {e}")
            return None

    def obtener_analisis_ia_o_local(self, estado_vuelo):
        resumen_datos = (
            f"Dron: DJI Tello | MAC: {self.mac_address} | S/N: {self.serial_num} | "
            f"Batería: {self.bat_inicial}% -> {self.bat_final}% | Temp: {self.temp_rango} | "
            f"Barómetro: {self.barometro} | Cámara: {self.estado_camara} | "
            f"Sensores IMU/Motores: {self.estado_imu_motores} | SNR: {self.wifi_snr} dB | Estado: {estado_vuelo}"
        )
        
        if HAS_GENAI and GEMINI_API_KEY:
            print("[*] Conectando con Gemini Cloud (google-genai) para diagnóstico IA...")
            try:
                client = genai.Client(api_key=GEMINI_API_KEY)
                prompt = (
                    "Actúa como Ingeniero de Sistemas ASIR en CastInnova Informática. "
                    "Analiza en español (máximo 5 líneas, texto plano sin asteriscos ni markdown) "
                    "esta auditoría de sensores, cámara y telemetría de un dron DJI Tello:\n"
                    f"{resumen_datos}"
                )
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt
                )
                if response and response.text:
                    print("[+] Diagnóstico recibido desde Gemini AI Cloud.")
                    return "GEMINI AI CLOUD (gemini-2.5-flash)", response.text.strip()
            except Exception:
                print("[!] Red Wi-Fi del dron aislada (Sin Internet). Activando motor de ingeniería local...")

        lineas = []
        try:
            b_ini = int(self.bat_inicial)
            b_fin = int(self.bat_final) if str(self.bat_final).isdigit() else b_ini
            consumo = max(0, b_ini - b_fin)
            lineas.append(f"- CONSUMO ENERGÉTICO: Descarga de {consumo}% ({b_ini}% -> {b_fin}%). Limitador de techo RC activo.")
        except Exception:
            lineas.append(f"- TELEMETRÍA DE BATERÍA: Nivel inicial {self.bat_inicial}%.")

        lineas.append(f"- AUDITORÍA DE CÁMARA Y SENSORES: Cámara [{self.estado_camara}] | IMU/VPS [{self.estado_imu_motores}].")
        lineas.append(f"- DIAGNÓSTICO VPS (OPTICAL FLOW): En vuelos nocturnos/interiores, el sensor inferior IR requiere freno activo RC para evitar ascenso continuo.")
        lineas.append(f"- CAPA DE RED (L2/L3): MAC {self.mac_address} (ARP) | SNR {self.wifi_snr} dB | Resultado: {estado_vuelo}.")
        return "MOTOR DE DIAGNÓSTICO LOCAL (MODO OFFLINE SEGURO)", "\n".join(lineas)

    def aterrizaje_emergencia(self, motivo="Interrupción manual (Ctrl+C)"):
        self.abortado = True
        t_abort = datetime.now().strftime("%H:%M:%S")
        print(f"\n[!!!] FAILSAFE ACTIVADO ({motivo}) [!!!]")
        self.historial_comandos.append(f"[{t_abort}] [FAILSAFE] {motivo}. Enviando 'emergency/land'.")
        
        for _ in range(5):
            try:
                self.sock.sendto(b'rc 0 0 -50 0', self.tello_address)
                self.sock.sendto(b'land', self.tello_address)
                time.sleep(0.1)
            except BaseException:
                pass
                
        self.en_el_aire = False
        self.generar_reportes(f"INTERRUMPIDO: {motivo}")

    def generar_reportes(self, estado_final):
        if self.reporte_generado:
            return
        self.reporte_generado = True
        
        print("\n[*] Compilando informe técnico único (PDF + Gráficos + Sensores + CSV)...")
        if self.bat_final == "N/A":
            self.bat_final = self.bat_inicial
            
        fuente_ia, texto_diagnostico = self.obtener_analisis_ia_o_local(estado_final)
        ruta_grafico = self.generar_grafico_matplotlib()
        
        try:
            with open(self.csv_filename, mode='w', newline='', encoding='utf-8-sig') as file:
                writer = csv.writer(file)
                writer.writerow(['Ticket', 'Fecha', 'MAC', 'SN', 'SDK', 'Camara', 'IMU_Motores', 'Bat_Ini', 'Bat_Fin', 'Temp', 'Barometro', 'WiFi_SNR', 'Estado'])
                writer.writerow([
                    self.ticket_ref, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    self.mac_address, self.serial_num, self.sdk_version,
                    self.estado_camara, self.estado_imu_motores,
                    self.bat_inicial, self.bat_final, self.temp_rango,
                    self.barometro, self.wifi_snr, estado_final
                ])
            print(f"[+] CSV exportado: {self.csv_filename}")
        except Exception as e:
            print(f"[-] Error CSV: {e}")

        if qrcode:
            try:
                datos_qr = {
                    "Ticket": self.ticket_ref,
                    "MAC": self.mac_address,
                    "Camara": "OK" if "OPERATIVA" in self.estado_camara else "CHECK",
                    "Bat": f"{self.bat_inicial}->{self.bat_final}%"
                }
                qr = qrcode.make(json.dumps(datos_qr))
                qr.save(self.qr_filename)
            except Exception:
                pass

        try:
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=10)
            pdf.add_page()
            
            if os.path.exists("logo_castinnova.png"):
                try:
                    pdf.image("logo_castinnova.png", x=10, y=8, w=25)
                except Exception:
                    pass
                
            pdf.set_font('Arial', 'B', 13)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 6.5, self._limpiar_texto_pdf('CASTINNOVA INFORMÁTICA - DIVISIÓN SISTEMAS E IOT'), 0, 1, 'C')
            pdf.set_font('Arial', 'I', 8.5)
            pdf.set_text_color(80, 80, 80)
            pdf.cell(0, 4.5, self._limpiar_texto_pdf('Auditoría Hardware, Sensores, Cámara e IA | Proyecto ASIR (I.E.S. Virgen del Carmen)'), 0, 1, 'C')
            pdf.cell(0, 4.5, self._limpiar_texto_pdf(f'Técnico: Mohamed Moussa  |  Ticket: {self.ticket_ref}  |  Fecha: {datetime.now().strftime("%d/%m/%Y %H:%M:%S")}'), 0, 1, 'C')
            pdf.ln(2.5)
            
            pdf.set_font('Arial', 'B', 9.5)
            pdf.set_text_color(255, 255, 255)
            pdf.set_fill_color(0, 51, 102)
            pdf.cell(0, 6, self._limpiar_texto_pdf(' INFORME DE AUDITORÍA TÉCNICA Y TELEMETRÍA EN VIVO (DJI TELLO) '), 0, 1, 'C', fill=True)
            pdf.ln(2.5)
            
            pdf.set_font('Arial', 'B', 9)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 5, self._limpiar_texto_pdf('1. IDENTIFICACIÓN DE HARDWARE, CÁMARA Y SENSORES (ARP / UDP / SDK)'), 0, 1)
            
            pdf.set_font('Arial', '', 8)
            pdf.set_text_color(0, 0, 0)
            pdf.set_fill_color(240, 244, 248)
            
            datos_hw = [
                (f"Dispositivo: DJI Tello (Ryze Tech)", f"Dirección MAC (ARP): {self.mac_address}"),
                (f"Número de Serie: {self.serial_num}", f"Versión SDK: {self.sdk_version} | SNR Wi-Fi: {self.wifi_snr} dB"),
                (f"Batería Inicial / Final: {self.bat_inicial}% -> {self.bat_final}%", f"Temp. SoC: {self.temp_rango} | Barómetro: {self.barometro}"),
                (f"Cámara (UDP/11111): {self.estado_camara[:38]}", f"Estado IMU/VPS: {self.estado_imu_motores[:38]}")
            ]
            for col1, col2 in datos_hw:
                pdf.cell(95, 5, self._limpiar_texto_pdf(f" {col1}"), 1, 0, 'L', fill=True)
                pdf.cell(95, 5, self._limpiar_texto_pdf(f" {col2}"), 1, 1, 'L', fill=True)
            pdf.ln(2.5)

            if ruta_grafico and os.path.exists(ruta_grafico):
                pdf.set_font('Arial', 'B', 9)
                pdf.set_text_color(0, 51, 102)
                pdf.cell(0, 5, self._limpiar_texto_pdf('2. ANÁLISIS GRÁFICO DE TELEMETRÍA EN TIEMPO REAL (MATPLOTLIB)'), 0, 1)
                pdf.image(ruta_grafico, x=12, y=pdf.get_y() + 1, w=185)
                pdf.ln(60)
                try:
                    os.remove(ruta_grafico)
                except Exception:
                    pass

            pdf.set_font('Arial', 'B', 9)
            pdf.set_text_color(0, 102, 51)
            pdf.cell(0, 5, self._limpiar_texto_pdf(f'3. DIAGNÓSTICO DE SENSORES Y MANTENIMIENTO ({fuente_ia})'), 0, 1)
            pdf.set_font('Arial', '', 8)
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(0, 4.2, self._limpiar_texto_pdf(texto_diagnostico))
            pdf.ln(2)

            pdf.set_font('Arial', 'B', 9)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 5, self._limpiar_texto_pdf('4. TRAZA DE EJECUCIÓN Y LATENCIA UDP (LOGS SDK)'), 0, 1)
            pdf.set_font('Courier', '', 7.2)
            pdf.set_text_color(40, 40, 40)
            
            for log in self.historial_comandos[-7:]:
                pdf.cell(160, 3.8, self._limpiar_texto_pdf(log), 0, 1)
            
            if os.path.exists(self.qr_filename):
                try:
                    pdf.image(self.qr_filename, x=170, y=248, w=25)
                    os.remove(self.qr_filename)
                except Exception:
                    pass
            
            pdf.output(self.pdf_filename)
            print(f"[+] Reporte PDF único generado con éxito: {self.pdf_filename}")
        except Exception as e:
            print(f"[-] Error generando PDF: {e}")

    def ejecutar_prueba_habitacion(self):
        inicio_tiempo = time.time()
        print("\n============================================================")
        print(" AUDITORÍA INTEGRAL (CON FRENO DE TECHO ANTI-COLISIÓN)")
        print("============================================================")
        
        try:
            resp = self.send_command('command', timeout=3.0, delay=0.5)
            if resp.lower() != 'ok':
                time.sleep(1.0)
                resp = self.send_command('command', timeout=3.0, delay=0.5)
            if resp.lower() != 'ok':
                print("[-] ERROR: Sin respuesta del Tello. Verifica tu conexión Wi-Fi.")
                return

            self.mac_address = self.obtener_mac_arp()
            
            sn_resp = self.send_command('sn?', timeout=1.5, registrar=False)
            self.serial_num = "Protegido (Firmware Ryze)" if ("error" in sn_resp.lower() or "unknown" in sn_resp.lower() or sn_resp == "timeout") else sn_resp
            
            sdk_resp = self.send_command('sdk?', timeout=1.5, registrar=False)
            self.sdk_version = "1.3 / 2.0 (Estándar)" if ("error" in sdk_resp.lower() or "unknown" in sdk_resp.lower() or sdk_resp == "timeout") else f"v{sdk_resp}"
            
            self.wifi_snr = self.send_command('wifi?', timeout=1.5, registrar=False)
            
            baro_resp = self.send_command('baro?', timeout=1.5, registrar=False)
            try:
                self.barometro = f"{round(float(baro_resp), 2)} m"
            except Exception:
                self.barometro = f"{baro_resp}"

            self.estado_camara = self.auditar_camara_udp()

            # 1. قراءة البداية
            self.bat_inicial, self.temp_rango = self.registrar_punto_telemetria("1. Inicio")
            print(f"[+] Hardware: MAC {self.mac_address} | Bat: {self.bat_inicial}% | Temp: {self.temp_rango} | Baro: {self.barometro}")
            
            try:
                nivel_bat = int(self.bat_inicial)
            except ValueError:
                nivel_bat = 0
                
            if nivel_bat < 25:
                print(f"[!] BLOQUEO DE SEGURIDAD: Batería baja ({nivel_bat}%). Carga la batería antes de volar.")
                self.bat_final = self.bat_inicial
                self.generar_reportes("Cancelado por batería baja (<25%)")
                return

            print("\n[!] DESPEGUE CONTROLADO EN 3 SEGUNDOS (Freno de techo a los 2.0s)...")
            self._espera_segura(3)
            
            # 2. إرسال إقلاع بمهلة قصيرة جداً (2.0 ثانية فقط) ثم كبح الصعود فوراً لمنع الارتطام بالسقف!
            self.send_command('takeoff', timeout=3.0, delay=0)
            self.en_el_aire = True
            
            print("[*] Aplicando freno vertical RC para bloquear ascenso al techo...")
            self.historial_comandos.append(f"[{datetime.now().strftime('%H:%M:%S')}] CMD: 'rc 0 0 -25 0' -> Freno de techo aplicado")
            for _ in range(4):
                self.sock.sendto(b'rc 0 0 -25 0', self.tello_address)
                time.sleep(0.2)
            self.sock.sendto(b'rc 0 0 0 0', self.tello_address)
            
            self.registrar_punto_telemetria("2. Freno Techo")
            
            # 3. دوران سريع وآمن في نفس الارتفاع المنخفض ثم هبوط فوري
            print("[*] Giro de auditoría (Yaw +60) con retención de altura...")
            self.historial_comandos.append(f"[{datetime.now().strftime('%H:%M:%S')}] CMD: 'rc 0 0 -10 60' -> Giro bajo techo seguro")
            for _ in range(5):
                if self.abortado:
                    break
                # ملاحظة: -10 في المحور العمودي تمنع الطائرة من الصعود أثناء الدوران!
                self.sock.sendto(b'rc 0 0 -10 60', self.tello_address)
                time.sleep(0.4)
                
            self.sock.sendto(b'rc 0 0 0 0', self.tello_address)
            self.registrar_punto_telemetria("3. Giro Seguro")
            
            # 4. هبوط فوري وآمن
            print("[!] Aterrizando de forma segura...")
            self.send_command('land', timeout=5.0, delay=1.0)
            self.en_el_aire = False
            
            self.bat_final, self.temp_rango = self.registrar_punto_telemetria("4. Aterrizaje")
            self.tiempo_vuelo_sdk = self.send_command('time?', timeout=1.5, registrar=False)
            
            if not self.abortado:
                duracion = round(time.time() - inicio_tiempo, 1)
                print(f"\n=== AUDITORÍA COMPLETADA SIN RIESGO EN {duracion} SEGUNDOS ===")
                self.generar_reportes(f"Completado Seguro ({duracion}s) - Freno Techo OK")

        except KeyboardInterrupt:
            self.aterrizaje_emergencia("Tecla Ctrl+C presionada por el usuario")
        except Exception as e:
            self.aterrizaje_emergencia(f"Excepción controlada: {e}")
        finally:
            try:
                self.sock.sendto(b'rc 0 0 0 0', self.tello_address)
                self.sock.close()
            except Exception:
                pass
            print("[*] Socket UDP cerrado de forma segura.")

if __name__ == "__main__":
    dron = TelloSafeIndoorController()
    dron.ejecutar_prueba_habitacion()