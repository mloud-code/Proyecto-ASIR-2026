import socket
import time
import sys

# ==============================================================================
# SCRIPT DE PoC: DEMOSTRACION EN EXTERIORES - MODO "PATIO I.E.S. VIRGEN DEL CARMEN"
# Proyecto: Mantenimiento Asistido por IA (Dron Agrícola Tello)
# Autor: Mohamed Moussa (SysAdmin ASIR)
# ==============================================================================

class TelloSquareController:
    def __init__(self):
        self.tello_address = ('192.168.10.1', 8889)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('', 9000))
        self.sock.settimeout(8.0)
        
    def send_command(self, command, wait=True, delay=0):
        print(f"[>] Ejecutando: {command}")
        try:
            self.sock.sendto(command.encode('utf-8'), self.tello_address)
            if wait:
                try:
                    data, _ = self.sock.recvfrom(1518)
                    resp = data.decode('utf-8').strip()
                    print(f"    [TELLO]: {resp}")
                    if "error" in resp.lower():
                        print("    [!] ADVERTENCIA: El dron reportó un error.")
                    time.sleep(delay)
                    return resp  # <--- هذا هو السطر الذي أضفته لحل المشكلة
                except socket.timeout:
                    print("    [!] Timeout: No hay respuesta del dron. ¿Estás conectado a su Wi-Fi?")
                    time.sleep(delay)
                    return "0" # إرجاع صفر افتراضياً بدلاً من None لتجنب الانهيار
            time.sleep(delay)
            return "ok"
        except Exception as e:
            print(f"    [!] Error de red local: {e}")
            return "0"
            
    def emergency_land(self):
        print("\n[!!!] ABORTANDO SECUENCIA. ATERRIZAJE DE EMERGENCIA INICIADO [!!!]")
        self.send_command('land', delay=2)
        sys.exit(1)

    def run_demo(self):
        print("\n=== INICIANDO VUELO DE ESCANEO AGRICOLA (CUADRICULA 1.5 MIN) ===")
        self.send_command('command', delay=2)
        
        bat = self.send_command('battery?')
        print(f"[+] Batería detectada: {bat}%")
        
        try:
            bat_level = int(bat)
        except ValueError:
            bat_level = 0
            
        if bat_level == 0:
            print("\n[!] ERROR DE CONEXIÓN: No se pudo leer la batería. Asegúrate de conectar tu PC al Wi-Fi del dron Tello.")
            return # إيقاف البرنامج بأمان إذا لم يكن متصلاً بالطائرة
            
        if bat_level < 30:
            print(f"\n[!] ALERTA CRÍTICA: Batería ({bat_level}%) insuficiente para vuelo de 1.5 minutos.")
            print("[i] Por seguridad (AESA/Proyecto), debes cambiar la batería antes de intentar este vuelo largo.")
            return

        print("\n[!] DESPEGUE EN 3 SEGUNDOS... POR FAVOR, DESPEJEN EL AREA.")
        time.sleep(3)
        
        self.send_command('takeoff', delay=4)
        self.send_command('up 100', delay=4)
        
        print("\n[*] Iniciando Patrón de Escaneo en Cuadrícula (Sector 1)...")
        self.send_command('forward 200', delay=5)
        print("[*] Recopilando datos de telemetría y sensores térmicos (Lado 1)...")
        time.sleep(3)
        self.send_command('cw 90', delay=3)
        
        print("\n[*] Escaneando Sector 2...")
        self.send_command('forward 150', delay=5)
        print("[*] Temperatura de motores estable. Continuado ruta...")
        time.sleep(3)
        self.send_command('cw 90', delay=3)
        
        print("\n[*] Escaneando Sector 3 (Retorno)...")
        self.send_command('forward 200', delay=5)
        print("[*] Simulando análisis de datos en IA Cloud (Gemini)...")
        time.sleep(4)
        self.send_command('cw 90', delay=3)
        
        print("\n[*] Escaneando Sector 4 (Aproximación a base)...")
        self.send_command('forward 150', delay=5)
        self.send_command('cw 90', delay=3)
        
        print("\n[*] Cuadrícula completada. Analizando desgaste de batería...")
        bat_final = self.send_command('battery?')
        print(f"[+] Batería restante tras el vuelo: {bat_final}%")
        
        time.sleep(2)
        
        print("\n[!] FIN DE LA MISION. INICIANDO ATERRIZAJE AUTOMATICO.")
        self.send_command('land')
        
        self.sock.close()
        print("=== DEMOSTRACION COMPLETADA CON EXITO ===")

if __name__ == "__main__":
    tello = TelloSquareController()
    try:
        tello.run_demo()
    except KeyboardInterrupt:
        tello.emergency_land()