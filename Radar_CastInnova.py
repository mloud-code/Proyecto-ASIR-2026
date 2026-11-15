from scapy.all import ARP, sniff

# قائمة لحفظ الأجهزة التي تم اكتشافها حتى لا يكرر طباعتها
macs_conocidas = set()

def detectar_nuevo_dispositivo(paquete):
    # نتحقق مما إذا كان الطرد هو رسالة ARP (التي يرسلها أي جهاز عند اتصاله)
    if paquete.haslayer(ARP):
        mac = paquete[ARP].hwsrc.upper() # استخراج الماك بحروف كبيرة
        ip = paquete[ARP].psrc           # استخراج الـ IP
        
        # إذا كان الماك جديداً ولم نره من قبل
        if mac not in macs_conocidas:
            macs_conocidas.add(mac)
            print(f"\n[+] ¡NUEVO DISPOSITIVO CONECTADO AL TALLER!")
            print(f"    IP Asignada : {ip}")
            print(f"    MAC Address : {mac}  <-- (Copia esto para Odoo)")
            print("-" * 50)

print("=== Radar CastInnova: Esperando conexiones (Cables o Wi-Fi)... ===")
print("Conecta un dispositivo para capturar su MAC automáticamente.\n")

# تشغيل المتشمم لمراقبة الشبكة باستمرار
sniff(filter="arp", prn=detectar_nuevo_dispositivo, store=0)