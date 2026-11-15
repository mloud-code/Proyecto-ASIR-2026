import socket
import time
import csv
import os
import json
from datetime import datetime

# 1. Manejo seguro de dependencias críticas
try:
    from fpdf import FPDF
except ImportError:
    print("[!] ERROR CRÍTICO: Falta 'fpdf'. Instala con la herramienta uv: uv pip install fpdf")
    exit(1)

try:
    import qrcode
except ImportError:
    print("[!] ADVERTENCIA: Falta 'qrcode'. Los reportes se generarán sin código QR. (uv pip install qrcode[pil])")
    qrcode = None # Permite que el script continúe sin QR

# Base de datos de inventario local de CastInnova
INVENTARIO_CASTINNOVA = {
    "Pasta térmica K5 Pro": True,
    "Pasta térmica MX-4": True,
    "Módulo ESP32": False,
    "Antena Wi-Fi 6": True,
    "Hélices DJI Agras": False,
    "Batería OEM Portátil": False,
    "Switch SICSOLINK": True
}

class CastInnovaDiagnostics:
    def __init__(self, datos_dispositivo):
        # Validación de tipos estrictos para evitar fallos por datos malformados
        if not isinstance(datos_dispositivo, dict):
            datos_dispositivo = {}

        self.tipo = str(datos_dispositivo.get("tipo", "Desconocido"))
        self.ip = str(datos_dispositivo.get("ip", "0.0.0.0"))
        self.mac = str(datos_dispositivo.get("mac", "00:00:00:00:00:00"))
        self.firmware_os = str(datos_dispositivo.get("os", "N/A"))
        
        # Validación segura del diccionario extra
        extra_data = datos_dispositivo.get("extra", {})
        self.detalles_extra = extra_data if isinstance(extra_data, dict) else {}
        
        self.ticket_ref = f"TKT-{datetime.now().strftime('%y%m')}-{str(id(self))[-4:]}"
        self.estacion_trabajo = "Lenovo ThinkPad T14s (SysAdmin ASIR)"
        
        self.ai_diagnosis_result = "Sin incidencias."
        self.ai_recommended_fix = "Ninguna acción requerida."
        self.repuestos_necesarios = []
        
        # PARCHE 1: Saneamiento robusto de nombres de archivo (Previene path traversal y caracteres inválidos en Windows/Linux)
        caracteres_prohibidos = ['/', '\\', '?', '%', '*', ':', '|', '"', '<', '>']
        nombre_limpio = self.tipo
        for char in caracteres_prohibidos:
            nombre_limpio = nombre_limpio.replace(char, '_')
        
        nombre_seguro = nombre_limpio.strip().replace(' ', '_').replace('(', '').replace(')', '')
        self.fecha_hora = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        self.csv_filename = f"CastInnova_Telemetria_{nombre_seguro}_{self.fecha_hora}.csv"
        self.pdf_filename = f"CastInnova_Reporte_{nombre_seguro}_{self.fecha_hora}.pdf"
        self.qr_filename = f"QR_{self.ticket_ref}.png"

    def generar_qr(self):
        if qrcode is None:
            return 
            
        try:
            datos_qr = {
                "Ticket": self.ticket_ref,
                "Dispositivo": self.tipo,
                "MAC": self.mac,
                "Diagnostico": self.ai_diagnosis_result,
                "Repuestos": self.repuestos_necesarios
            }
            qr = qrcode.make(json.dumps(datos_qr))
            qr.save(self.qr_filename)
        except Exception as e:
            print(f"[!] Aviso menor: No se pudo generar QR para {self.ip}. Detalles: {e}")

    def verificar_inventario(self):
        try:
            if not self.repuestos_necesarios:
                return "No se requieren repuestos de hardware."
                
            resultado_inventario = ""
            for pieza in self.repuestos_necesarios:
                disponible = INVENTARIO_CASTINNOVA.get(pieza, False)
                estado = "EN STOCK (Furgoneta/Taller CADE Jaén)" if disponible else "REQUIERE PEDIDO (Sin stock)"
                resultado_inventario += f"- {pieza}: {estado}\n"
            return resultado_inventario
        except Exception:
            return "Error al verificar el inventario local."

    def generar_pdf(self):
        self.generar_qr()
        
        try:
            pdf = FPDF()
            pdf.add_page()
            
            # PARCHE 2: Manejo de imagen corrupta o ausente. El reporte sobrevive sin el logo.
            if os.path.exists("logo_castinnova.png"):
                try:
                    pdf.image("logo_castinnova.png", x=10, y=8, w=30)
                except Exception as img_err:
                    print(f"[!] Advertencia: No se pudo cargar el LOGO (posible archivo corrupto). Omitiendo. ({img_err})")
                
            pdf.set_font('Arial', 'B', 15)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 10, 'CASTINNOVA - TALLER DE SISTEMAS E IOT', 0, 1, 'C')
            
            pdf.set_font('Arial', 'I', 10)
            pdf.set_text_color(100, 100, 100)
            pdf.cell(0, 5, 'Técnico de Sistemas e Infraestructura: Mohamed Moussa (Autónomo)', 0, 1, 'C')
            pdf.cell(0, 5, f'Ref. Odoo / Ticket: {self.ticket_ref}', 0, 1, 'C')
            pdf.ln(10)
            
            pdf.set_font('Arial', 'B', 12)
            pdf.set_text_color(255, 255, 255)
            pdf.set_fill_color(0, 51, 102)
            pdf.cell(0, 8, f' REPORTE TÉCNICO MÚLTIPLE: {self.tipo.upper()}', 0, 1, 'L', fill=True)
            pdf.ln(3)
            
            pdf.set_font('Arial', 'B', 10)
            pdf.set_text_color(0, 0, 0)
            
            ancho_col = 95
            pdf.cell(ancho_col, 7, f'Fecha: {datetime.now().strftime("%d/%m/%Y %H:%M:%S")}', 0, 0)
            pdf.cell(ancho_col, 7, f'Dirección IP: {self.ip}', 0, 1)
            pdf.cell(ancho_col, 7, f'Dirección MAC: {self.mac}', 0, 0)
            pdf.cell(ancho_col, 7, f'OS / Firmware: {self.firmware_os}', 0, 1)
            
            # PARCHE 3: Fuerza conversión a String para evitar caídas de FPDF con valores numéricos o booleanos
            for key, value in self.detalles_extra.items():
                pdf.cell(ancho_col, 7, f'{str(key)}: {str(value)}', 0, 1)
                
            pdf.ln(5)
            
            pdf.set_font('Arial', 'B', 12)
            pdf.set_fill_color(240, 240, 240)
            pdf.cell(0, 8, ' Diagnóstico Técnico, Logística e IA:', 0, 1, 'L', fill=True)
            pdf.ln(2)
            
            pdf.set_font('Arial', 'B', 10)
            pdf.set_text_color(153, 0, 0)
            pdf.cell(0, 6, 'Anomalía Detectada:', 0, 1)
            pdf.set_font('Arial', '', 10)
            pdf.set_text_color(0, 0, 0)
            
            diag_seguro = str(self.ai_diagnosis_result).replace('\r', '')
            pdf.multi_cell(0, 6, diag_seguro)
            pdf.ln(3)
            
            pdf.set_font('Arial', 'B', 10)
            pdf.set_text_color(0, 102, 51)
            pdf.cell(0, 6, 'Plan de Reparación:', 0, 1)
            pdf.set_font('Arial', '', 10)
            pdf.set_text_color(0, 0, 0)
            fix_seguro = str(self.ai_recommended_fix).replace('\r', '')
            pdf.multi_cell(0, 6, fix_seguro)
            pdf.ln(3)
            
            pdf.set_font('Arial', 'B', 10)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 6, 'Disponibilidad de Repuestos (Inventario Automático):', 0, 1)
            pdf.set_font('Arial', '', 10)
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(0, 6, self.verificar_inventario())
            
            # Incrustar QR si existe
            if os.path.exists(self.qr_filename):
                try:
                    pdf.image(self.qr_filename, x=160, y=pdf.get_y() - 20, w=35)
                except Exception:
                    pass
                
                # Limpieza segura del archivo QR temporal
                try:
                    os.remove(self.qr_filename)
                except OSError:
                    pass
            
            pdf.output(self.pdf_filename)
            print(f"[+] Reporte PDF exportado de forma segura: {self.pdf_filename}")
            
        except PermissionError:
            print(f"[-] ERROR DE PERMISOS: No se pudo guardar '{self.pdf_filename}'. Cierra el visor de PDF si lo tienes abierto.")
        except Exception as e:
            print(f"[-] ERROR CRÍTICO al generar PDF para {self.ip}. Reporte cancelado. Detalles: {e}")

    def generar_csv(self):
        try:
            with open(self.csv_filename, mode='w', newline='', encoding='utf-8-sig') as file:
                writer = csv.writer(file)
                writer.writerow(['Ticket', 'Timestamp', 'Dispositivo', 'IP', 'MAC', 'Estado'])
                writer.writerow([self.ticket_ref, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.tipo, self.ip, self.mac, self.ai_diagnosis_result])
        except PermissionError:
            print(f"[-] ERROR DE PERMISOS: Cierra Excel/LibreOffice si tienes abierto '{self.csv_filename}'")
        except Exception as e:
            print(f"[-] ERROR INESPERADO al escribir CSV para {self.ip}: {e}")

    def simular_diagnostico(self):
        print(f"\n[>] Analizando nodo de red: {self.tipo} ({self.ip})...")
        time.sleep(0.5) 
        
        try:
            tipo_lower = self.tipo.lower()
            
            if "dron" in tipo_lower:
                self.ai_diagnosis_result = "Error térmico crítico en motores."
                self.ai_recommended_fix = "Aplicar pasta térmica K5 Pro en módulos VRM."
                self.repuestos_necesarios = ["Pasta térmica K5 Pro", "Hélices DJI Agras"]
                
            elif "sensor" in tipo_lower:
                self.ai_diagnosis_result = "Pérdida de paquetes por antena defectuosa."
                self.ai_recommended_fix = "Reemplazar módulo ESP32 y Antena Wi-Fi."
                self.repuestos_necesarios = ["Módulo ESP32", "Antena Wi-Fi 6"]
                
            elif "portátil" in tipo_lower or "portatil" in tipo_lower:
                self.ai_diagnosis_result = "Despliegue FOG OK. Nivel de degradación de batería crítico (Menos del 60%)."
                self.ai_recommended_fix = "1. Entregar equipo con SO instalado.\n2. Presupuestar cambio de batería al cliente."
                self.repuestos_necesarios = ["Batería OEM Portátil"]
                
            elif "pc 1" in tipo_lower or "escritorio" in tipo_lower:
                self.ai_diagnosis_result = "Despliegue de imagen completado."
                self.ai_recommended_fix = "Validación S.M.A.R.T correcta."
                self.repuestos_necesarios = []
                
            elif "servidor" in tipo_lower:
                self.ai_diagnosis_result = "Verificación periódica completada con éxito."
                self.ai_recommended_fix = "Sistemas operativos y servicios estables."
                self.repuestos_necesarios = []

            else:
                self.ai_diagnosis_result = "Equipo desconocido pero respondiendo a red."
                self.ai_recommended_fix = "Revisar logs manualmente."
                
            # Ejecución segura de generación de reportes
            self.generar_csv()
            self.generar_pdf()
            
        except Exception as e:
            print(f"[-] ERROR DURANTE EL DIAGNÓSTICO LÓGico del equipo {self.ip}: {e}")

if __name__ == "__main__":
    print("=== CastInnova: Sistema Avanzado de Diagnóstico Offline (Modo Seguro) ===")
    
    dispositivos = [
        # 1. Equipamiento Agrícola Inteligente (Smart Agro)
        {
            "tipo": "Dron Agrícola", 
            "ip": "192.168.1.211", 
            "mac": "60:60:1F:A3:B2:C1", 
            "os": "Firmware Agrícola v03",
            "extra": {
                "Marca y Modelo": "DJI Agras T20",
                "Número de Serie (S/N)": "1581F4RG98A3B2C",
                "Estado de Garantía": "Fuera de Garantía",
                "Temperatura Motores": "82°C (Crítica)",
                "Coordenadas GPS": "Lat: 37.7795° N, Lon: -3.7849° W",
                "Posicionamiento": "RTK Fijo",
                "Salud de Batería": "85% (120 Ciclos)"
            }
        },
        {
            "tipo": "Sensor Agrícola (IoT)", 
            "ip": "192.168.1.212", 
            "mac": "A4:CF:12:8B:7C:6D", 
            "os": "FreeRTOS (ESP32)",
            "extra": {
                "Marca y Modelo": "CastInnova SmartAgro Sensor V1",
                "Número de Serie (S/N)": "CIS-2026-0045",
                "Estado de Garantía": "En Garantía (Propio)",
                "Coordenadas GPS": "Lat: 37.7812° N, Lon: -3.7855° W",
                "Ubicación": "Sector 4 (Olivar Sur)",
                "Uptime": "45 Días, 12 Horas",
                "Señal de Red (RSSI)": "-65 dBm"
            }
        },
        
        # 2. Equipos Cliente (Diagnóstico y Despliegue de Sistemas)
        { 
            "tipo": "Cliente Portátil", 
            "ip": "192.168.1.203", 
            "mac": "F8:E4:3B:2A:1C:7D", 
            "os": "Windows 11 Pro",
            "extra": {
                "Marca y Modelo": "Lenovo ThinkPad T14s",
                "Número de Serie (S/N)": "PF3B9X2L",
                "Estado de Garantía": "En Garantía (Soporte Premium)",
                "Temperatura CPU": "45°C (Normal)",
                "Ubicación": "Taller CastInnova",
                "Salud de Batería": "58% (Desgaste Alto)"
            }
        },
        {
            "tipo": "Cliente PC 1 (Despliegue FOG - Escritorio)", 
            "ip": "192.168.1.201", 
            "mac": "00:1A:2B:3C:4D:5E", 
            "os": "Ubuntu Server 26.04 LTS",
            "extra": {
                "Marca y Modelo": "HP ProDesk 600 G6",
                "Número de Serie (S/N)": "CZC1234567",
                "Estado de Garantía": "Fuera de Garantía",
                "Salud de Disco (S.M.A.R.T)": "Óptima (Sectores OK)",
                "Memoria RAM": "16 GB DDR4 (Verificada)",
                "Ubicación": "Taller CastInnova (CADE Jaén)"
            }
        },
        
        # 3. Infraestructura de Red (Servidores)
        {
            "tipo": "Servidor Local (Infraestructura ASIR)", 
            "ip": "192.168.1.10", 
            "mac": "90:1B:0E:5B:31:A1", 
            "os": "Windows Server 2025",
            "extra": {
                "Marca y Modelo": "Dell PowerEdge R440",
                "Número de Serie (S/N)": "J8B3C21",
                "Estado de Garantía": "En Garantía (Soporte Pro)",
                "Estado Almacenamiento": "Volumen RAID 1 (Espejo) - Sincronizado y Activo",
                "Coordenadas GPS": "Lat: 37.7792° N, Lon: -3.7845° W (CADE Jaén - Despacho 6.2)",
                "Uptime": "120 Días, 4 Horas",
                "Servicios Activos": "FOG Project (PXE), Servidor DNS (Bind9), ERP Odoo"
            }
        }
    ]
    
    # Bucle indestructible global: Si un dispositivo falla, la ejecución continúa con el resto sin detenerse
    for d in dispositivos:
        try:
            sistema = CastInnovaDiagnostics(d)
            sistema.simular_diagnostico()
        except Exception as e:
            print(f"[-] ERROR FATAL al procesar el nodo {d.get('ip', 'Desconocido')}. El sistema continuará con el siguiente. Detalles: {e}")
            continue
            
    print("\n=== Operación Finalizada con Éxito ===")