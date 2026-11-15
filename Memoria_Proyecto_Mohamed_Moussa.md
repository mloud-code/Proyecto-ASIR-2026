---
title: "Plataforma de Mantenimiento: PXE e IA Cloud"
subtitle: "I.E.S. Virgen del Carmen — Proyecto Intermodular ASIR"
author: "Mohamed Moussa"
date: "2ASIR B (2026-2027)"
titlepage: true
titlepage-color: "1e3d59"
titlepage-text-color: "FFFFFF"
titlepage-logo: "LOGO.png"
toc: true
toc-own-page: true
toc-depth: 3
numbersections: true
fontsize: 11pt
linestretch: 1.25
geometry: "top=2.3cm, bottom=2.3cm, left=2.2cm, right=2.2cm"
head-left: "Plataforma de Mantenimiento: PXE e IA Cloud"
head-right: "2ASIR B (2026-2027)"
foot-left: "Mohamed Moussa"
foot-right: ""
template: eisvogel
header-includes:
  - \usepackage{xurl}
  - \setlength{\emergencystretch}{3em}
---

\newpage

# Definición y justificación

## Breve descripción del Proyecto.

En este proyecto he montado una plataforma práctica de mantenimiento informático pensada para el trabajo diario de un taller técnico o de un aula de informática. La idea es juntar dos tareas que hacemos siempre los técnicos de sistemas: instalar sistemas operativos por cable de red (usando arranque PXE con **FOG Project**) y revisar el estado físico de los equipos de forma automática con un programa hecho en **Python** (`tello_agri_system_VF.py`) que se apoya en la Inteligencia Artificial de Google (**Gemini API**).

Para montarlo sin gastar en servidores caros, he usado mi propio portátil de trabajo (**Lenovo ThinkPad T14s**) con **Hyper-V** en Windows 11 Pro. Dentro he creado una máquina virtual con **Ubuntu Server 26.04 LTS** (`192.168.1.10`) donde corre el servidor FOG. Esta máquina sale hacia el exterior por un adaptador USB-C de `2.5 Gbps` conectado directamente a un switch físico **SICSOLINK**. Así tengo mi propia red rápida y totalmente separada de la red del instituto.

Desde este entorno lanzo mi script en Python, que se encarga de auditar **5 nodos distintos de la red**:
1. Un dron agrícola de fumigación en modo prueba de concepto (`192.168.1.211`).
2. Una sonda IoT con placa ESP32 que mide la humedad de la tierra en el olivar (`192.168.1.212`).
3. Un portátil de cliente recién instalado por red PXE (`192.168.1.203`).
4. Una estación de trabajo de sobremesa clonada con FOG (`192.168.1.201`).
5. El propio servidor principal de producción en Linux (`192.168.1.10`).

El script lee los valores de cada equipo (temperaturas, desgaste de batería, velocidad de clonado, pérdida de paquetes Wi-Fi y estado de los discos en `RAID 1`), consulta a la API libre de **Google Gemini (`gemini-2.5-flash`)** —o usa mis propias reglas locales si en ese momento no hay internet—, mira si tengo repuestos en mi taller (*CastInnova Informática*, en el CADE de Jaén) y saca al momento **5 archivos CSV** para Excel y **5 informes técnicos en PDF** con sus gráficas y código QR.

**Por qué es útil este montaje en el trabajo real**

En el día a día de un taller se pierde muchísimo tiempo en dos cosas: ir ordenador por ordenador pinchando un pendrive USB para instalar Windows o Linux, y luego escribir a mano los informes para explicar al cliente qué pieza falla y qué presupuesto tiene. Con mi proyecto soluciono las dos cosas de golpe:

- **Bloque de Red y Sistemas (PXE):** Enciendo varios ordenadores vacíos a la vez y se clonan solos por el cable de red a `2.5 Gbps`.
- **Bloque de Python, IoT e IA:** En unos segundos tengo 5 informes PDF limpios que me dicen dónde está el fallo y si tengo el repuesto en la estantería del taller o si hay que pedirlo fuera.

**Nota:** Todo el código en Python y los ficheros del proyecto están guardados en mi repositorio de GitHub: <https://github.com/mloud-code/Proyecto-ASIR-2026>

> **Idea clave de este apartado:** Lo mejor para un técnico no es esperar a que un ordenador o un dron se apague por un calentón, sino ver antes en una gráfica que un motor sube a 82 °C o que una batería va ya por el 58% de vida útil y cambiar el repuesto a tiempo.

\newpage

## Finalidad y rendimiento deseado.

Lo que busco con este proyecto es juntar de forma práctica lo que hemos aprendido en los dos años de **ASIR**: máquinas virtuales, redes locales, servidores Linux (DHCP, TFTP, NFS), seguridad y programación en Python aplicada al hardware.

En concreto, me puse cuatro metas técnicas que el sistema tenía que cumplir sí o sí:

1. **Que mi red no toque la red del instituto:** Mi servidor DHCP solo puede dar direcciones IP a los equipos enchufados a mi switch SICSOLINK. No puede escaparse ni un solo paquete DHCP hacia la red de clase del *I.E.S. Virgen del Carmen*.
2. **Que las clonaciones por cable vayan rápido de verdad:** Usar tarjetas normales de `100 Mbps` o `1 Gbps` frena mucho al pasar imágenes grandes. Con el adaptador USB-C de `2.5 Gbps`, cables Cat6a y el switch Multi-Gigabit, buscaba clonar un disco NVMe entero en unos 3 minutos.
3. **Que el script de Python nunca se quede colgado:** Al recoger datos con hilos (`threading`) o al llamar a internet, si algo tarda más de la cuenta o si no hay Wi-Fi en el aula, el programa no puede dar un pantallazo de error. Tiene que saltar solo a su modo local y terminar el trabajo.
4. **Que los 5 PDFs salgan bien a la primera:** Al ejecutar el comando en consola, el programa tiene que comprobar que las gráficas no estén en blanco (`4 series en ax1, 4 en ax2`), guardar los `.csv` y maquetar los 5 informes PDF en menos de 15 segundos.

**Tabla de valores que me marqué para comprobar el rendimiento**

Para no hablar a ojo, preparé esta tabla con los números mínimos que quería conseguir y lo que me dio el sistema en las pruebas reales:

| Qué quería medir | Mínimo aceptable | Lo que conseguí en las pruebas | Cómo lo he comprobado |
| :--- | :--- | :--- | :--- |
| **Respuesta de servicios Linux** | Menos de `5 ms` | Entre `0.3 ms` y `1.1 ms` | Midiendo `dhcpd`, `tftpd` y `nfsd` |
| **Velocidad clonando por PXE** | `1.0 Gbps` | `2.45 Gbps` sostenidos | Clonando la estación HP por cable 2.5G |
| **Aviso por calor en el dron** | Cortar a los `75 °C` | Salta alerta a `82 °C` (`ESC #2`) | Regla de temperatura en el Nodo 1 |
| **Aviso de batería gastada** | Avisar bajo el `70%` | Detecta batería al `58%` | Lectura ACPI (`33.1 Wh` de `57.0 Wh`) |
| **Revisión de las gráficas** | 0 gráficas vacías | `4 series en ax1 y 4 en ax2` | Contador automático en `matplotlib` |
| **Tiempo en sacar los 5 PDFs** | Menos de 30 segundos | Unos 10 segundos en total | Consola de VS Code y `CastInnova_Debug.log` |

> **Resumen de rendimiento:** Cuando haces un programa para usarlo de verdad en el taller, lo que importa es que no te falle delante del cliente. Por eso le metí un archivo de log propio y una comprobación que cuenta las barras y líneas de cada gráfica antes de pegarla en el PDF.

\newpage

## Servicios que cumplirá el sistema una vez implantado.

Una vez encendido todo el montaje, la plataforma da cinco servicios técnicos claros dentro de nuestra red local:

- **1. Reparto de IPs y arranque por red (DHCP y TFTP en la VM-1):**
  El servidor Ubuntu (`192.168.1.10`) escucha cuando un PC de la red se enciende pidiendo arrancar por LAN, le asigna una IP libre entre la `192.168.1.201` y la `192.168.1.210`, y le pasa por TFTP el archivo de arranque (`undionly.kpxe` si es BIOS antigua o `ipxe.efi` si es UEFI).
- **2. Clonado rápido de ordenadores (PXE Imaging con FOG):**
  Nos deja subir la imagen de un ordenador ya instalado con todos sus programas y volcarla por red (usando NFS y HTTP) a los demás equipos del taller a `2.45 Gbps`, revisando después que el disco NVMe y la memoria RAM estén sanos.
- **3. Lectura de datos de campo Agro-IoT (Dron y Sonda de Olivar):**
  Con un hilo separado en Python (`threading.Thread`), el sistema procesa los registros de un dron agrícola (`192.168.1.211`, mirando el caudal de la bomba en litros/minuto y la temperatura de los 4 variadores `ESC`) y de una sonda de olivar con chip ESP32 (`192.168.1.212`, midiendo la humedad de la tierra y los paquetes que se pierden por mala cobertura `MQTT`).
- **4. Diagnóstico automático con IA o con reglas de taller (Gemini + Motor Local):**
  Prepara un resumen en JSON con los datos de cada nodo y se lo manda por HTTPS al modelo **`gemini-2.5-flash`** para que nos redacte el diagnóstico en 3 puntos. Si estamos sin internet o sin la clave API puesta, entra a funcionar al instante el **Motor de Auditoría CastInnova** con las reglas técnicas que yo mismo he programado.
- **5. Control de almacén y creación de informes PDF con QR:**
  El script mira qué piezas hacen falta para cada reparación y las busca en mi diccionario `INVENTARIO_CASTINNOVA`. En el PDF deja escrito si tengo el repuesto en el taller (`EN STOCK - Almacén CADE Jaén`) o si hay que pedirlo (`SOLICITADO A PROVEEDOR MAYORISTA`), y le estampa abajo un código QR para verificar el ticket con el móvil.

## Evaluación de diversas soluciones alternativas.

Antes de dejar el proyecto como está ahora, di bastantes vueltas a otras ideas que al final descarté por motivos prácticos:

1. **Sobre el dron: Traer un dron agrícola real (DJI Agras) frente a usar mi DJI Tello + Simulación en Python.**
   Como soy piloto certificado de drones, sé perfectamente que meter un dron agrícola industrial como el *DJI Agras T20* en un aula es inviable: vale más de 10.000 euros, pesa muchísimo y es ilegal volarlo dentro de un edificio. Lo más sensato fue comprar un dron pequeño **DJI Tello** de segunda mano (47,50 EUR) para hacer las pruebas físicas de conexión y caída de batería, y programar en Python una simulación realista (`_vuelo_simulado`) con los datos exactos de un dron agrícola y de una sonda de olivar en Jaén.
2. **Sobre cómo instalar los equipos: Pendrive USB (Ventoy) frente a servidor PXE (FOG Project).**
   En el taller tengo mi pendrive de 1 TB con *Ventoy* para formatear equipos sueltos. Pero para un proyecto de segundo de ASIR, ir ordenador por ordenador con un USB es hacer trabajo manual. Montar **FOG Project** demuestra que sabes administrar redes y automatizar despliegues grandes.
3. **Sobre las máquinas virtuales: VirtualBox frente a Hyper-V.**
   Aunque en muchos módulos usamos *VirtualBox*, en mi portátil con Windows 11 Pro funciona mucho más fino **Hyper-V**. Al ser un hipervisor de Tipo 1 integrado en Windows, gasta menos memoria RAM y no me dio ni un solo corte al puentear el adaptador USB-C de `2.5 Gbps`.
4. **Sobre la IA: Correr un modelo local pesado (Ollama) frente a usar Gemini API con respaldo local.**
   Mi ThinkPad T14s tiene 16 GB de RAM. Si tengo abierto Windows 11, las máquinas virtuales de Ubuntu y encima intento correr un modelo de IA local con *Ollama*, el procesador se pone al 100% y la batería vuela. Llamando por HTTPS a la **API libre de Gemini** no gasto nada de mi RAM y tengo respuesta en un par de segundos.

**Tabla resumen de las opciones que comparé**

| Parte del sistema | Lo que descarté | Lo que elegí al final | Por qué me quedé con esta opción |
| :--- | :--- | :--- | :--- |
| **Virtualización** | VirtualBox / VMware | **Microsoft Hyper-V** | Viene en Windows 11 Pro, gasta poca RAM y va directo con la tarjeta USB 2.5G. |
| **Clonado en red** | USB Ventoy / Windows WDS | **FOG Project (Linux)** | Es software libre, muy rápido por red y clona tanto Windows como Linux. |
| **Parte Dron e IoT** | Volar un Agras en clase | **DJI Tello + PoC en código** | El Tello es barato y seguro, y el script modela sin riesgo los datos del olivar. |
| **Motor de IA** | IA local pesada (Ollama) | **Gemini API + Motor Local** | No frena mi portátil y, si nos quedamos sin internet, responde el motor local. |
| **Red de pruebas** | Red del aula (100M / 1G) | **Switch 2.5G Aislado** | Cero peligro de chocar con el DHCP del instituto y clona a `2.45 Gbps`. |

## Justificación de la solución elegida.

Al final me decidí por este montaje (**Hyper-V + Ubuntu Server con FOG + Switch SICSOLINK 2.5G + Motor Python con Gemini API**) por cuatro razones muy claras:

- **Sale muy bien de precio:** Aprovechando mi portátil de trabajo y usando programas libres junto con la API gratuita de Gemini (`0,00 EUR`), solo he tenido que gastar **152,50 EUR** en comprar el switch de 2.5G, el adaptador USB-C, el sensor ESP32 y el dron de segunda mano.
- **Une todo lo que es ser técnico ASIR:** En un solo proyecto mezclo hardware puro (baterías ACPI, temperaturas, discos NVMe en `RAID 1`), redes rápidas a `2.5 Gbps`, demonios de Linux (`dhcpd`, `tftpd`, `nfsd`) y código en Python.
- **Funciona siempre, haya o no haya internet:** Gracias al doble sistema que programé en `tello_agri_system_VF.py`, si un día falla el Wi-Fi de clase o cambia la clave de la API, el programa no se para: saca los 5 informes usando las reglas de ingeniería locales.
- **Tiene sentido aquí en Jaén:** Unir el mantenimiento informático de ordenadores y servidores con la revisión de drones agrícolas y sondas de humedad para el olivar encaja al 100% con lo que piden las empresas y cooperativas de nuestra tierra.

> **Conclusión del Bloque 1:** No hace falta tener un presupuesto gigante para montar una plataforma seria. Si aíslas bien la red con un switch de 2.5 Gbps, usas Linux para el arranque PXE y automatizas los informes con Python, ahorras horas de trabajo desde el primer día.

\newpage

# Planificación

## Estructura general del proyecto.

Para no tener líos de cables ni meter basura en la red del instituto, organicé todo el proyecto en cuatro bloques muy fáciles de distinguir en mi esquema técnico:

![Esquema Técnico de Arquitectura](Esquema_Proyecto_Mohamed_Moussa_1.png)

**Explicación de los bloques del esquema**

1. **El Portátil como Servidor (`Host de Virtualización Lenovo ThinkPad T14s`):**
   Uso mi portátil con **Windows 11 Pro** y **Hyper-V**. Dentro de la red virtual tengo configurados dos bloques:
   - **VM-1 (Ubuntu Server 26.04 LTS - Servicios Core - `192.168.1.10`):** Es el corazón de la red PXE. Tiene instalado **FOG Project**, los servicios DHCP, TFTP y NFS, y guarda las imágenes sobre dos discos en espejo (`mdadm RAID 1`).
   - **VM-2 / Entorno de Gestión (`192.168.1.11` / Host `192.168.1.20`):** Es la parte de control y monitorización desde donde manejo la clave de la IA (`API Key Management`) y ejecuto el script `tello_agri_system_VF.py` en Visual Studio Code.
2. **La Red Física Aislada a 2.5 Gbps (`Adaptador USB-C y Switch Multi-Gigabit`):**
   Al puerto USB-C del portátil le pincho el adaptador de red **AISENS A109-0710** (`2.5 Gbps`) con la IP estática `192.168.1.100`. De ahí sale un cable **UTP Cat6a** hacia el switch **SICSOLINK G6402BF** (que lleva 4 puertos RJ45 de 2.5G y 2 puertos SFP+ de 10G). Toda esta red está físicamente suelta de la red del instituto.
3. **Los Equipos y Nodos que auditamos (`LAN Cliente y LAN PoC / IoT`):**
   - **Rama por cable (LAN Cliente):** Los ordenadores que conecto por cable Cat6 al switch para instalarles el sistema por PXE y revisar su hardware: la **Estación de Trabajo FOG** (`192.168.1.201`), el **Cliente PC 2** (`192.168.1.202`) y el **Portátil de Cliente** (`192.168.1.203`).
   - **Rama Agro-IoT (LAN PoC / IoT):** Los dos equipos de campo incluidos dentro del plan de red para la auditoría en Python: el **Dron Agrícola (PoC)** con la IP `192.168.1.211` y la **Sonda IoT de Olivar (ESP32)** con la IP `192.168.1.212`.
4. **La Conexión con la IA (`Cloud IA - Gemini API`):**
   Por HTTPS (puerto `443`), el script manda las lecturas de los nodos a la API de Google Gemini y recoge el diagnóstico para meterlo en el PDF.

**Tabla de direcciones IP y MAC del proyecto (Tabla IPAM)**

Para no equivocarme al configurar los ficheros de Linux ni el código de Python, armé esta tabla dentro de la red `192.168.1.0/24` (máscara `255.255.255.0`):

| Equipo / Nodo | Dirección IP | Dirección MAC / Interfaz | Función dentro del proyecto |
| :--- | :--- | :--- | :--- |
| **Servidor Core (Nodo 5)** | `192.168.1.10` | `90:1B:0E:5B:31:A1` | Servidor FOG PXE, DHCP, TFTP, NFS y discos RAID 1 |
| **Máquina Gestión (VM-2)** | `192.168.1.11` | Hyper-V vSwitch | Apoyo de monitorización y gestión IPAM |
| **Host Windows 11** | `192.168.1.20` | Interfaz Gestión Host | Control de Hyper-V, VS Code y motor Python |
| **Adaptador AISENS USB-C** | `192.168.1.100` | USB-C 3.2 a 2.5GbE | Enlace físico a 2.5 Gbps entre portátil y switch |
| **Estación FOG (Nodo 4)** | `192.168.1.201` | `00:1A:2B:3C:4D:5E` | PC HP ProDesk 600 G6 clonado por PXE a `2.45 Gbps` |
| **Cliente PC 2 (Aula)** | `192.168.1.202` | Cable Cat6 (Puerto 2) | Segundo PC para probar el arranque PXE simultáneo |
| **Portátil Cliente (Nodo 3)** | `192.168.1.203` | `F8:E4:3B:2A:1C:7D` | Lenovo ThinkPad T14s (Auditoría de batería y CPU) |
| **Dron Agrícola (Nodo 1)** | `192.168.1.211` | `60:60:1F:A3:B2:C1` | Telemetría de vuelo, caudal de bomba y calor ESC |
| **Sonda Olivar (Nodo 2)** | `192.168.1.212` | `A4:CF:12:8B:7C:6D` | Placa ESP32 (Humedad de tierra y pérdida MQTT) |

**Tabla de puertos de red que utiliza la plataforma**

Para configurar el firewall sin cortar ningún servicio importante, tuve en cuenta estos puertos:

| Protocolo | Puerto | Origen | Destino | Para qué se usa en el laboratorio |
| :--- | :--- | :--- | :--- | :--- |
| **UDP** | `67 / 68` | PCs Cliente | `192.168.1.10` | Demonio `isc-dhcp-server` (Repartir IP en el arranque PXE) |
| **UDP** | `69` | PCs Cliente | `192.168.1.10` | Demonio `tftpd-hpa` (Descargar el fichero `undionly.kpxe`) |
| **TCP/UDP** | `2049` | PCs Cliente | `192.168.1.10` | Demonio `nfs-kernel-server` (Volcar la imagen de sistema) |
| **TCP** | `80 / 443` | Navegador | `192.168.1.10` | Entrar al panel web de administración de FOG Project |
| **UDP** | `8889 / 8890` | Script Python | Nodo Dron | Canales de órdenes y recepción de datos de telemetría |
| **TCP** | `1883` | Sonda ESP32 | Gestión / Broker | Envío de lecturas de humedad del suelo por protocolo MQTT |
| **TCP** | `443` | Script Python | Google Gemini | Petición segura por HTTPS al modelo `gemini-2.5-flash` |

> **Por qué repartí así las IPs:** Dejar del `.10` al `.100` para los servidores, del `.201` al `.210` para los ordenadores que piden IP por DHCP al clonar, y del `.211` en adelante para el dron y la sonda evita que el servidor DHCP le dé por error a un ordenador la misma IP que tiene un sensor.

\newpage

## Documentación técnica necesaria.

Para montar todo paso a paso sin ir a ciegas, me apoyé en cuatro tipos de documentos:

- **Mi esquema de red y mi tabla de IPs/MACs:** El plano de la Figura 1 y la tabla de arriba, que usé como chuleta para poner exactamente las mismas direcciones en Ubuntu y en el script de Python.
- **Las guías de FOG Project y de Ubuntu Server:** Para configurar bien el archivo de red de **Netplan**, comprobar el estado del **`mdadm RAID 1`** y dejar fino el archivo `/etc/dhcp/dhcpd.conf` para que arranque tanto en ordenadores viejos (BIOS) como nuevos (UEFI).
- **Manuales técnicos de telemetría, baterías ACPI y sensores:** Para saber a partir de cuántos grados peligra un variador electrónico `ESC` (`75 °C`), qué valores de humedad y señal `RSSI` son normales en un ESP32 en el campo y cómo leer la capacidad real en `Wh` de una batería de portátil.
- **Documentación oficial de las librerías de Python (`google-genai`, `matplotlib`, `fpdf`, `qrcode`):** Para ver cómo conectar con Gemini 2.5 Flash, cómo dibujar gráficas sin que se abran ventanas emergentes (`matplotlib.use('Agg')`) y cómo cuadrar las celdas en el PDF.

## Fases de ejecución.

Organizar las **40 horas de trabajo** en **5 fases** me ayudó mucho a no mezclar problemas; hasta que no funcionaba bien una fase, no pasaba a la siguiente:

1. **Fase 1: Preparar Hyper-V y montar la red física de 2.5 Gbps (6 horas).**
   Hacer el esquema de IPs, activar Hyper-V en Windows 11 Pro, enchufar el adaptador USB-C AISENS al switch SICSOLINK con cables Cat6a y crear el conmutador virtual aislado.
2. **Fase 2: Instalar Ubuntu Server, el RAID 1 y FOG Project (10 horas).**
   Crear la `VM-1` (`192.168.1.10`), montar el espejo de discos `RAID 1`, fijar la IP con Netplan, instalar FOG Project y probar con ordenadores reales que el menú PXE salía por pantalla al pulsar `F12`.
3. **Fase 3: Pruebas con el dron físico y preparación de los datos de los 5 nodos (6 horas).**
   Probar el dron DJI Tello de segunda mano y la placa ESP32, anotar sus consumos y temperaturas, y armar la estructura de datos de los 5 equipos que iba a revisar el programa.
4. **Fase 4: Programar `tello_agri_system_VF.py` y conectarlo con Gemini API (12 horas).**
   Fue la fase más larga: programar la clase `CastInnovaDiagnostics`, limpiar los logs en `CastInnova_Debug.log`, conectar con Gemini poniendo el respaldo local por si falla internet, cruzar las averías con el stock del taller y ajustar al milímetro las gráficas y los PDFs.
5. **Fase 5: Batería de pruebas completa y redacción de la memoria (6 horas).**
   Correr el script auditando los 5 nodos, revisar los 5 CSV y los 5 PDFs generados, sacar las capturas de pantalla y escribir esta memoria en Markdown pasándola a PDF con Pandoc y Eisvogel.

**Tabla del tiempo dedicado a cada fase**

| Fase del proyecto | Tareas que hice | Horas | Qué quedó listo al terminar |
| :--- | :--- | :--- | :--- |
| **Fase 1: Red y Hyper-V** | Plano de IPs, switch 2.5G y `vSwitch` en USB-C | 6 h | Red física `192.168.1.0/24` aislada y activa |
| **Fase 2: Servidor PXE** | VM-1 Ubuntu, Netplan, `RAID 1` y FOG Project | 10 h | Clientes arrancando e instalando por red LAN |
| **Fase 3: Dron y Sensores** | Pruebas con Tello/ESP32 y perfiles de los 5 nodos | 6 h | Umbrales de calor, batería y red definidos |
| **Fase 4: Script Python** | Código `tello_agri_system_VF.py`, IA, gráficas y PDF | 12 h | Motor de auditoría funcionando sin errores |
| **Fase 5: Test y Memoria** | Pruebas finales, capturas, GitHub y este PDF | 6 h | Los 5 reportes PDF exportados y memoria lista |
| **TOTAL PROYECTO** | **Trabajo completo de principio a fin** | **40 h** | **Plataforma probada al 100%** |

\newpage

## Recursos a utilizar, con presupuesto detallado:

A continuación detallo lo que cuesta montar este sistema en un caso real, separando mis horas de trabajo técnico, el hardware comprado y el software.

### Humanos.

- **Técnico Superior Administrador de Sistemas (ASIR) y Piloto de Drones certificado por AESA/EASA (Categoría Abierta A1/A3 — ID: `ESP-RP-000000159964`):** 40 horas de trabajo técnico (redes, servidores Linux/Windows, programación en Python y pruebas), cobradas a una tarifa normal de taller de **25,00 EUR/hora**.
- **Subtotal Recursos Humanos:** **1.000,00 EUR**

### Hardware.

Para ajustar el gasto al máximo, he usado mi propio portátil de trabajo como servidor de virtualización y solo he comprado la parte de red de `2.5 Gbps` y los equipos de pruebas IoT:

- **Dron DJI Tello (Comprado de segunda mano para pruebas):** **47,50 EUR**
- **Módulo Sensor IoT (Placa ESP32-WROOM + sensor digital DHT22):** **15,00 EUR**
- **Portátil Host Lenovo ThinkPad T14s (AMD Ryzen PRO, 16 GB RAM, 1 TB NVMe):** **0,00 EUR** *(Equipo propio de mi trabajo).*
- **Switch Multi-Gigabit SICSOLINK G6402BF (4 puertos 2.5G RJ45 + 2 SFP+ 10G):** **45,00 EUR**
- **Adaptador AISENS A109-0710 (USB-C 3.2 a 2.5 Gbps) y cables UTP Cat6a:** **45,00 EUR**
- **Subtotal Hardware:** **152,50 EUR**

### Software.

Todos los sistemas y programas elegidos vienen ya con la licencia de mi portátil o son herramientas libres (*Open Source*) y gratuitas:

- **Sistema Operativo Host (Windows 11 Pro con Hyper-V activado):** **0,00 EUR** *(Licencia OEM del portátil).*
- **Sistema Operativo Servidor (Ubuntu Server 26.04 LTS - Kernel 6.8):** **0,00 EUR** *(Software libre GPL).*
- **Plataforma de Clonación PXE (FOG Project):** **0,00 EUR** *(Software libre Open Source).*
- **Herramientas de Programación (Python 3, VS Code, Git, Pandoc, MiKTeX):** **0,00 EUR** *(Gratuitas).*
- **Motor de Inteligencia Artificial (Google Gemini API `gemini-2.5-flash`):** **0,00 EUR** *(Uso de la API libre / nivel gratuito de Google).*
- **Subtotal Software:** **0,00 EUR**

**Tabla resumen del presupuesto completo**

| Partida del presupuesto | Qué incluye exactamente | Cantidad | Coste Total (EUR) |
| :--- | :--- | :--- | :--- |
| **1. Recursos Humanos** | Técnico ASIR / Piloto A1/A3 (`ESP-RP-000000159964`) | 40 horas (25 EUR/h) | 1.000,00 EUR |
| **2. Hardware IoT y PoC** | Dron DJI Tello (segunda mano) + ESP32/DHT22 | 1 lote | 62,50 EUR |
| **3. Hardware de Red 2.5G** | Switch SICSOLINK 2.5G + Adaptador AISENS + Cat6a | 1 lote | 90,00 EUR |
| **4. Equipos de Cómputo** | Portátil Host Lenovo ThinkPad T14s y PCs de aula | Propios | 0,00 EUR |
| **5. Software y Gemini API** | Hyper-V, Ubuntu, FOG, Python, FPDF y Gemini API | Licencias y API libre | 0,00 EUR |
| **COSTE TOTAL PROYECTO** | **Proyecto completo funcionando** | **—** | **1.152,50 EUR** |

> **Cuentas claras para un taller:** Preparar a mano 15 ordenadores para un cliente (instalar sistema, drivers, programas y revisar el hardware) te lleva fácil 15 horas de trabajo. Con mi red PXE a `2.5 Gbps` y el script en Python, en 45 minutos tienes los 15 equipos clonados y con su informe PDF individual listo. En solo **3 o 4 encargos** ya has recuperado de sobra los **1.152,50 EUR**.

\newpage

## Criterios de calidad y seguridad.

Para trabajar de forma profesional y no tener fallos inesperados, he aplicado estas reglas de calidad y seguridad en todo el proyecto:

- **Calidad en el código y en los informes:**
  En `tello_agri_system_VF.py` puse comprobaciones desde las primeras líneas (`try / import`) para que, si falta alguna librería como `fpdf` o `matplotlib`, el programa te avise claramente qué comando `pip install` tienes que poner. Además, silencié los mensajes internos de otras librerías con `logging.basicConfig(level=logging.ERROR)` para que en la consola y en el archivo `CastInnova_Debug.log` solo salgan los mensajes limpios de mi auditoría. También limpié los nombres de los archivos quitando barras o símbolos raros (`/\?%*:|"<>()`) antes de guardar cada PDF.
- **Seguridad en la red y cuidado con las contraseñas:**
  El servidor DHCP corre encerrado en su switch físico SICSOLINK para no molestar nunca a la red del instituto. Y para proteger mi cuenta de Google, la clave `GEMINI_API_KEY` jamás se escribe dentro del código fuente; se lee desde las variables de entorno del sistema con `os.environ.get("GEMINI_API_KEY", "")`. Así el repositorio de GitHub está 100% limpio de contraseñas.
- **Seguridad física de las máquinas y del dron:**
  En las pruebas físicas el dron lleva siempre sus protectores de hélices puestos. Y en la parte de sistemas, el servidor principal guarda todo sobre dos discos en espejo (`mdadm RAID 1`) y el script vigila que ningún motor pase de `75 °C` sin dar la alerta.

**Tabla de riesgos que podían pasar y cómo los controlé**

| Qué podía salir mal | Peligro | Cómo lo dejé solucionado en el proyecto |
| :--- | :--- | :--- |
| **Meter mi DHCP en la red de clase** | Muy Alto | Switch físico separado y `vSwitch` en Hyper-V atado solo al USB-C. |
| **Subir por descuido mi clave API a GitHub** | Alto | Leer la clave desde el sistema con `os.environ.get("GEMINI_API_KEY")`. |
| **Quedarme sin internet durante la prueba** | Medio | Entra a funcionar solo el `Motor de Auditoría CastInnova` (reglas locales). |
| **Que un PDF salga con la gráfica en blanco** | Medio | El código cuenta antes que haya `4 series en ax1 y 4 en ax2`. |
| **Que se rompa un disco del servidor FOG** | Medio | Servidor montado sobre una matriz en espejo `mdadm RAID 1 (/dev/md0)`. |

## Normativa aplicable.

El proyecto cumple con las tres normativas oficiales que regulan los drones, los datos personales y el cableado de red en España y en la Unión Europea:

- **Normativa de Drones de AESA / EASA (Reglamento de Ejecución UE 2019/947):**
  Tengo el título oficial de piloto a distancia en categoría abierta (**A1/A3**) expedido por AESA con número de identificación **`ESP-RP-000000159964`** (con validez hasta el `04/09/2031` y código seguro de verificación CSV: `AESASGEEPGEE0000M25G97VCCG8KDA`). Como piloto titulado sé que un dron agrícola pesado no se puede volar dentro de un centro educativo ni en casco urbano sin permisos específicos; por eso las pruebas físicas de interior se hacen con un minidron de menos de 250 gramos (el DJI Tello pesa 80 g con protectores) y la telemetría del dron agrícola (*DJI Agras T20*) se procesa mediante simulación en el código con seguridad total.
- **Protección de Datos y Privacidad — RGPD (UE 2016/679) y LOPDGDD:**
  La plataforma no usa cámaras para grabar caras de compañeros ni guarda nombres de personas, DNI ni datos privados. Tanto en los `.csv` como en los `.pdf` y en las consultas a Gemini solo viajan datos técnicos de máquinas (direcciones IP de laboratorio, direcciones MAC, temperaturas y estado de discos o baterías).
- **Estándares de cableado de red (IEEE 802.3bz — 2.5GBASE-T):**
  Todas las conexiones entre el adaptador USB-C AISENS, el switch SICSOLINK y los equipos cliente se han montado con latiguillos **UTP Cat6 y Cat6a** siguiendo la norma IEEE 802.3bz para asegurar los `2.5 Gbps` reales sin interferencias.

\newpage

# Ejecución/Simulación

## Elaboración de la documentación técnica.

Al pasar de los planos al montaje real, dividí el trabajo técnico en dos bloques principales: dejar lista la infraestructura de virtualización y red para el clonado PXE, y programar de arriba a abajo el motor en Python **`tello_agri_system_VF.py`**.

**1. Montaje del puente de red en Hyper-V y servicios del Servidor Core (VM-1)**

En mi portátil Lenovo ThinkPad T14s (Windows 11 Pro), abrí Hyper-V y creé un conmutador virtual **Externo** llamado `vSwitch-PXE-Aislado`, atándolo únicamente al chip `Realtek USB 2.5GbE` del adaptador USB-C AISENS.

Sobre ese conmutador arranqué la máquina virtual principal `VM-1` (**Ubuntu Server 26.04 LTS**, Kernel 6.8, con IP estática `192.168.1.10`), donde dejé configurados:
- El almacenamiento en espejo **`mdadm RAID 1 (/dev/md0)`** con sus dos discos activos (`[UU]`) para asegurar las imágenes de sistema.
- Los demonios principales de **FOG Project**: `isc-dhcp-server` (repartiendo IPs del `.201` al `.210`), `tftpd-hpa` (entregando el arranque por red) y `nfs-kernel-server` (sirviendo los bloques de clonación).

**2. Cómo está construido por dentro el script `tello_agri_system_VF.py`**

Para que el código fuera limpio y no se repitieran funciones, programé la clase **`CastInnovaDiagnostics`**. Cada vez que el bucle principal le pasa uno de los 5 equipos de la red, la clase ejecuta estos 6 pasos en orden:

```text
+--------------------------------------------------------------------+
| RECORRIDO INTERNO DEL MOTOR: tello_agri_system_VF.py               |
+--------------------------------------------------------------------+
  [1. Crear Ticket]    -> Genera referencia unica (TKT-AAMM-N0X) y
       |                  limpia los nombres para el CSV y el PDF.
       v
  [2. Hilo Telemetria] -> Si el nodo es 'dron', lanza un Thread aparte
       |                  (_vuelo_simulado) leyendo bomba y ESC #2.
       v
  [3. Motor Hibrido]   -> ¿Hay clave GEMINI_API_KEY y salida a internet?
       |                  |-- SI: Consulta HTTPS a Gemini 2.5 Flash.
       |                  +-- NO: Aplica Motor Local de CastInnova.
       v
  [4. Cruzar Stock]    -> Busca los repuestos en el diccionario local
       |                  INVENTARIO_CASTINNOVA (En Stock / Proveedor).
       v
  [5. Crear Graficas]  -> Dibuja 2 graficas con Matplotlib (ax1, ax2) y
       |                  revisa que tengan sus 4 series completas.
       v
  [6. Exportar Todo]   -> Guarda el archivo .CSV (para Excel) y maqueta
                          el informe .PDF en A4 con su codigo QR.
+--------------------------------------------------------------------+
```

**Qué audita exactamente el script en cada uno de los 5 nodos**

Dentro del bloque `if __name__ == "__main__":` (en la lista `dispositivos`), dejé definidos los 5 escenarios técnicos que procesa la plataforma:

- **Nodo 1 (`Dron Agrícola Pulverización` — IP `192.168.1.211` | MAC `60:60:1F:A3:B2:C1`):**
  Modela un dron *DJI Agras T20* (`DJI Agras Flight Core v04.02`). El hilo de telemetría detecta dos averías claras de campo: el variador electrónico **`ESC #2` ha subido a `82 °C`** por culpa del polvo agrícola (superando el límite seguro de `75 °C`), y la **`Boquilla #3` tiene un atasco del 15%**, haciendo caer el caudal de la bomba de `3.9 L/min` a `3.1 L/min`.
- **Nodo 2 (`Nodo IoT Sonda de Olivar` — IP `192.168.1.212` | MAC `A4:CF:12:8B:7C:6D`):**
  Audita una sonda *CastInnova SmartAgro Probe V2* con `FreeRTOS v10.5 (ESP32-WROOM)`. Las lecturas de tierra del olivar son buenas (`24.5%` de humedad volumétrica y `1.4 dS/m`), pero el enlace inalámbrico sufre una atenuación fuerte (`RSSI -65 dBm`) con un **`8.2%` de pérdida de paquetes MQTT** porque el conector de antena `U.FL` está sulfatado por la humedad.
- **Nodo 3 (`Portátil Corporativo Cliente` — IP `192.168.1.203` | MAC `F8:E4:3B:2A:1C:7D`):**
  Audita un portátil *Lenovo ThinkPad T14s (Ryzen PRO)* recién instalado por PXE con `Windows 11 Pro 24H2`. El procesador trabaja muy fresco (`45 °C` en reposo) y el disco NVMe de 512 GB está al `99%`, pero el informe de energía ACPI saca a la luz que **la batería interna está muy degradada: solo retiene `33.1 Wh` de los `57.0 Wh` de fábrica (`58%` de salud tras 410 ciclos)**, por lo que necesita cambio en el taller.
- **Nodo 4 (`Estación de Trabajo FOG` — IP `192.168.1.201` | MAC `00:1A:2B:3C:4D:5E`):**
  Audita un PC *HP ProDesk 600 G6 Microtower* clonado por red con `Ubuntu Server 26.04 LTS`. Confirma que el volcado Multicast por la tarjeta `RTL8125 2.5GbE` llegó a **`2.45 Gbps`** (tardando solo `3m 12s`) y que tanto el disco NVMe (`S.M.A.R.T. 100%`) como los 16 GB de RAM DDR4 (`Memtest86+ OK`) están perfectos.
- **Nodo 5 (`Servidor Core Producción` — IP `192.168.1.10` | MAC `90:1B:0E:5B:31:A1`):**
  Audita nuestro servidor principal en Hyper-V (`Ubuntu Server 26.04 LTS`, Kernel 6.8). Verifica que la matriz `mdadm RAID 1 (/dev/md0)` está sincronizada al `100% [UU]`, con muy poca carga (`Load Avg: 0.22`) y con los demonios `isc-dhcp`, `tftpd-hpa`, `nfsd` e IPAM contestando entre **`0.3 ms` y `1.1 ms`**.

## Grado de cumplimiento de las previsiones de orden y tiempo previstas.

Terminé todo el proyecto dentro de las **40 horas** previstas y siguiendo el orden de las 5 fases, aunque tuve que compensar el tiempo entre dos partes:

- **Dónde fui más rápido de lo previsto (Red física y servidor Linux):**
  Como en mi trabajo como autónomo en *CastInnova* monto redes y servidores muy a menudo, configurar el switch SICSOLINK de 2.5G, dejar fijo el Netplan en Ubuntu Server y levantar FOG Project me salió casi del tirón, ahorrándome unas 3 horas sobre el horario previsto.
- **Dónde eché más horas (Maquetación de los PDFs y gráficas en Python):**
  Esas 3 horas que gané en sistemas las invertí enteras en dejar perfecto el script `tello_agri_system_VF.py`. Cuadrar al milímetro las coordenadas en `FPDF` para que las tablas, las dos gráficas de `matplotlib` y el código QR entraran siempre en una sola hoja A4 sin pisarse ni saltar a una segunda página me dio bastante trabajo de prueba y error.

## Aplicación de criterios de calidad establecidos.

Todos los puntos de calidad que me había marcado se cumplieron y quedaron demostrados en las pruebas:

- **Clonación real a velocidad Multi-Gigabit:** El enlace de `2.5 Gbps` respondió sin cuellos de botella, clonando la estación de trabajo a `2.45 Gbps` en `3 minutos y 12 segundos`.
- **Validación matemática de las gráficas:** Antes de meter cada imagen en el PDF, el método `generar_grafico_nodo()` suma los elementos dibujados en cada eje (`len(ax1.lines) + len(ax1.patches)`), confirmando en consola: `[OK] Gráfico validado (servidor): 4 series en ax1, 4 en ax2`.
- **Logs limpios y CSV listos para Excel:** El archivo `CastInnova_Debug.log` guarda solo lo importante sin llenarse de basura de otras librerías, y los 5 archivos `.csv` se exportan con formato `utf-8-sig` para que al abrirlos en Excel se lean bien todas las tildes y el símbolo `°C`.

## Normas de seguridad aplicadas.

Durante todas las sesiones de trabajo respeté al 100% las medidas de seguridad:

1. **Comprobación física del switch antes de encender la VM-1:** Nunca arranqué el servicio DHCP de FOG sin mirar antes los cables del switch SICSOLINK para estar seguro de que no había nada enchufado a la pared del aula.
2. **Código limpio de claves privadas:** Comprobé antes de subir nada a GitHub que la línea 77 del script leyera la clave solo desde el sistema (`os.environ.get("GEMINI_API_KEY", "")`).
3. **Captura segura de interrupciones:** Todo el bucle de auditoría lleva bloques `try / except` para que, si un equipo da fallo o si pulso `Ctrl + C` para parar la demostración, el programa borre los archivos temporales de imagen y salga sin romper nada.

\newpage

## Localización y descripción de problemas.

Como pasa siempre que montas un proyecto real desde cero, por el camino me salieron cuatro problemas técnicos que tuve que investigar y resolver:

1. **Problema 1: Los ordenadores cliente daban `Server response timeout` al arrancar por PXE.**
   En los primeros intentos, al encender un PC conectado al switch y darle a `F12`, no encontraba el servidor DHCP de mi máquina virtual o la placa base bloqueaba el archivo de arranque por culpa del *Secure Boot*.
2. **Problema 2: Batería muy gastada en el dron Tello usado y cómo probar datos agrícolas de olivar en clase.**
   El dron DJI Tello de segunda mano tenía la batería bastante degradada (duraba unos 6 minutos) y, además, en un aula de informática no teníamos físicamente una bomba de fumigación ni un variador trifásico de un *DJI Agras T20* para forzar un calentón a `82 °C`.
3. **Problema 3: Cierres del programa por culpa de `UnicodeEncodeError` en FPDF y consola llena de avisos molestos.**
   La librería `FPDF` trabaja con codificación `latin-1`. En cuanto se colaba algún signo raro o un emoji en el texto de diagnóstico, Python lanzaba un error fatal y cortaba el PDF. Además, al activar los logs, `matplotlib` y `httpcore` llenaban la pantalla con decenas de líneas internas.
4. **Problema 4: Qué hacer si el día de la presentación o en el taller no hay conexión a internet para Gemini.**
   Si el script dependiera por obligación de conectarse a los servidores de Google, cualquier corte de Wi-Fi en clase nos dejaría sin diagnóstico en los informes.

## Propuesta razonada de soluciones alternativas.

Para arreglar de raíz cada uno de los cuatro problemas anteriores, apliqué estas soluciones:

1. **Solución al arranque PXE (Ajustar el `vSwitch` en Hyper-V y la BIOS de los PCs):**
   Revisando los adaptadores en Windows 11 vi que el tráfico no salía por donde debía. Atée el conmutador virtual externo (`vSwitch-PXE-Aislado`) en exclusiva al adaptador USB-C AISENS, desactivé el *Secure Boot* en la BIOS de los PCs de prueba y dejé configurado FOG para entregar `undionly.kpxe` / `ipxe.efi`. Mano de santo: cargaron el menú a la primera.
2. **Solución a los datos de vuelo y campo (Programar el hilo `_vuelo_simulado` y los perfiles de los 5 nodos):**
   Para no depender de que la batería vieja del Tello nos dejara tirados a mitad de una prueba y poder auditar maquinaria real del campo de Jaén, programé un hilo paralelo (`threading.Thread(target=self._vuelo_simulado)`) y estructuré los diccionarios de los 5 nodos con lecturas reales de taller y de olivar. Así el sistema demuestra siempre cómo detecta cada fallo de principio a fin.
3. **Solución a los textos del PDF y al ruido de consola (Crear `_limpiar_texto_pdf` y `logger_castinnova`):**
   Programé el método `_limpiar_texto_pdf()` (línea 124), que pasa cualquier texto por `.encode('latin-1', 'replace').decode('latin-1')` antes de escribirlo en el PDF, acabando para siempre con los cuelgues por tildes o símbolos. Y para limpiar la pantalla, puse `logging.basicConfig(level=logging.ERROR)` y creé mi propio canal `logger_castinnova` con `propagate = False`.
4. **Solución para no depender de internet (Sistema híbrido: Gemini Cloud + Motor Local CastInnova):**
   Diseñé el método `consultar_gemini_api()` con doble vía: si detecta clave `GEMINI_API_KEY` y conexión a internet, le pide el informe en vivo a **Gemini 2.5 Flash**; si estamos sin internet o sin clave, entra directo el **`[Motor Local] Aplicando reglas de auditoría técnica CastInnova...`** sin perder ni un segundo y sacando los 5 PDFs completos.

> **Aprendizaje práctico de esta parte:** Un buen programa de administración de sistemas no es el que funciona solo cuando todo va bien, sino el que sabe qué hacer cuando se cae internet, cuando entra un carácter raro o cuando falla una batería.

\newpage

## Descripción de la batería de pruebas que corroboren el buen funcionamiento del sistema.

Para comprobar que todo el montaje funcionaba redondo, pasé una batería de 6 pruebas revisando desde los cables y el servidor Linux hasta el último PDF generado:

1. **Prueba 1 — Servidor Core (`192.168.1.10`):** Mirar que la matriz `mdadm RAID 1 (/dev/md0)` esté sincronizada (`[UU]`) y medir el tiempo de respuesta de los demonios `dhcpd`, `tftpd-hpa` y `nfsd`.
2. **Prueba 2 — Estación de Trabajo FOG (`192.168.1.201`):** Clonar el equipo *HP ProDesk 600 G6* por el enlace de `2.5 Gbps` y comprobar después la velocidad alcanzada y el estado S.M.A.R.T. del disco NVMe y la RAM.
3. **Prueba 3 — Portátil de Cliente (`192.168.1.203`):** Desplegar la imagen de *Windows 11 Pro 24H2* en el *Lenovo ThinkPad T14s*, revisar la temperatura del procesador Ryzen PRO y leer la salud de la batería por ACPI.
4. **Prueba 4 — Dron Agrícola (`192.168.1.211`):** Ejecutar el hilo de telemetría y comprobar que saltan las alertas por los `82 °C` en el variador `ESC #2` y la caída de caudal a `3.1 L/min` en la `Boquilla #3`.
5. **Prueba 5 — Sonda de Olivar (`192.168.1.212`):** Comprobar que lee bien el `24.5%` de humedad del suelo y que avisa del `8.2%` de paquetes perdidos por mala señal (`-65 dBm`) en la antena del ESP32.
6. **Prueba 6 — Cruce de almacén y creación de los 5 PDFs:** Correr el script completo y verificar que se guardan los 5 archivos `.csv` y los 5 informes `.pdf` con sus gráficas dobles y códigos QR.

**Tabla de resultados de la batería de pruebas**

| ID Test | Equipo / IP probada | Qué se ha probado exactamente | Resultado obtenido en el test | Estado |
| :--- | :--- | :--- | :--- | :--- |
| **TEST-01** | Servidor (`192.168.1.10`) | Espejo `RAID 1` y latencia de servicios | `RAID 1 [UU]` 100% y respuesta de `0.3 a 1.1 ms` | **OK** |
| **TEST-02** | Estación (`192.168.1.201`) | Velocidad clonado PXE y salud NVMe/RAM | Clonado a `2.45 Gbps` en `3m 12s`; NVMe 100% | **OK** |
| **TEST-03** | Portátil (`192.168.1.203`) | Windows 11 PXE, grados CPU y batería | CPU fresca (`45 °C`); caza batería al `58%` | **OK** |
| **TEST-04** | Dron PoC (`192.168.1.211`) | Hilo de vuelo, caudal bomba y calor ESC | Salta alerta en `ESC #2` (`82 °C`) y boquilla | **OK** |
| **TEST-05** | Sonda IoT (`192.168.1.212`) | Humedad tierra olivar y pérdida MQTT | Suelo `24.5%` OK; alerta `8.2% Packet Loss` | **OK** |
| **TEST-06** | Motor Global (`5/5 Nodos`) | Gráficas `ax1/ax2`, stock, CSV y 5 PDFs | Creados los `5 CSV` y `5 PDF` con 0 fallos | **OK** |

\newpage

**Demostración real en mi ordenador (Captura de Visual Studio Code)**

Aquí dejo la captura de pantalla real de mi portátil corriendo `tello_agri_system_VF.py` en **Visual Studio Code**. En la parte de arriba se ve el código donde lee la variable `GEMINI_API_KEY` y la lista de repuestos de mi taller (`INVENTARIO_CASTINNOVA`), y abajo en la consola se ve cómo termina de auditar el quinto nodo (`Servidor Core Producción 192.168.1.10`), valida las 4 series de las gráficas y exporta los 5 reportes en PDF:

![Ejecución real del script en la terminal de VS Code](capt_cade_python.png)

**Cómo cruza el script las averías con el stock de mi taller en CADE Jaén**

Fijándonos en las líneas 79 a 86 de la captura de arriba, el diccionario `INVENTARIO_CASTINNOVA` tiene apuntado qué piezas tengo ahora mismo en el cajón del taller (`True`) y cuáles se me han acabado (`False`). Al generar cada PDF, el programa cruza los datos solo:

- **En el Nodo 1 (`Dron Agrícola`):** Pide `Pasta térmica K5 Pro` (como está en `True`, imprime **EN STOCK en Almacén CADE Jaén**) y `Boquillas TeeJet / Hélices Agras` (como está en `False`, imprime **SOLICITADO A PROVEEDOR MAYORISTA**).
- **En el Nodo 2 (`Sonda de Olivar`):** Pide un `Módulo ESP32-WROOM-32U (Conector U.FL)` (`False` $\rightarrow$ **SOLICITADO A PROVEEDOR MAYORISTA**) y una `Antena Direccional 8dBi (Wi-Fi / LoRa)` (`True` $\rightarrow$ **EN STOCK**).
- **En el Nodo 3 (`Portátil de Cliente`):** Pide una `Batería OEM Lenovo ThinkPad (57Wh)` (`False` $\rightarrow$ **SOLICITADO A PROVEEDOR MAYORISTA**).
- **En los Nodos 4 y 5 (`Estación FOG` y `Servidor Core`):** Como no tienen ninguna avería, su lista de piezas está vacía (`[]`) y el informe pone: *"No se requiere sustitución de componentes físicos. Equipo validado en producción"*.

\newpage

**Muestra visual de los informes técnicos generados**

En esta imagen se muestra cómo quedan presentados los informes técnicos de auditoría y diagnóstico de la plataforma:

![Muestra de los Informes generados](Muestra_Informes_Auditoría_Diagnóstico.jpeg)

**Cómo está organizado por dentro cada informe PDF que saca el programa**

Cada uno de los 5 archivos PDF que salen a la carpeta del proyecto (por ejemplo, `CastInnova_Reporte_5_Servidor_Core_Producci_20261115_144948.pdf`) sale maquetado en una sola hoja A4 dividida en **5 partes muy claras**:

1. **Cabecera del taller y número de ticket:** Lleva arriba los datos de *CastInnova Informática - Ingeniería de Sistemas, Redes y Agro-IoT*, mi nombre como ingeniero responsable (*Mohamed Moussa*), la referencia del ticket (`Ref: TKT-2611-N0X-...`), la fecha/hora y el título azul indicando qué nodo es (`1/5` al `5/5`).
2. **Bloque 1 — Tabla gris de datos técnicos:** Una tabla de dos columnas con la IP, la dirección MAC, el sistema operativo o firmware y las 6 lecturas principales de esa máquina.
3. **Bloque 2 — Gráfica doble de rendimiento (`ax1` y `ax2`):** Mete la imagen que ha generado `matplotlib` a `150 DPI` con dos gráficas: a la izquierda la evolución de caudal, humedad, batería, velocidad PXE o latencia, y a la derecha las temperaturas, pérdidas de paquetes o estado del RAID.
4. **Bloque 3 y 4 — Dictamen técnico y Plan de mantenimiento:** En el bloque 3 (en rojo) salen los 3 puntos del diagnóstico explicando la avería (indicando si lo ha redactado `GEMINI 2.5 FLASH` o el `MOTOR DE AUDITORÍA CASTINNOVA`), y en el bloque 4 (en verde) dice paso a paso cómo repararlo en el taller.
5. **Bloque 5 — Repuestos del almacén y código QR:** Abajo a la izquierda lista las piezas necesarias diciendo si están en stock en CADE Jaén, y en la esquina inferior derecha lleva el **código QR** con los datos del ticket en JSON para leerlo con el teléfono móvil.

\newpage

# Documentación del sistema

## Introducción.

En este cuarto bloque he preparado una guía práctica paso a paso para explicar cómo se instala, cómo se configura y cómo se usa todo el sistema desde cero. La idea es que cualquier compañero de clase o cualquier técnico pueda seguir estos pasos en su ordenador y dejar funcionando tanto el servidor PXE en Hyper-V como el programa de auditoría en Python.

## Manual de instalación.

**Paso 1: Activar Hyper-V y crear el conmutador virtual aislado en Windows 11 Pro**

1. En Windows 11 Pro, abrimos el menú Inicio, buscamos **"Activar o desactivar las características de Windows"**, marcamos las casillas de **Hyper-V** y reiniciamos el portátil.
2. Enchufamos el adaptador **USB-C AISENS (2.5 Gbps)** al portátil y tiramos un cable de red UTP Cat6a desde el adaptador hasta el **puerto 1 del switch SICSOLINK**.
3. Abrimos **PowerShell como Administrador** y ejecutamos estos comandos para crear el conmutador virtual externo unido solo a esa tarjeta USB-C y ponerle la IP `192.168.1.100`:

```powershell
# 1. Mirar cómo se llama nuestro adaptador de red USB-C 2.5G
Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, LinkSpeed

# 2. Crear el conmutador virtual externo aislado para el proyecto
New-VMSwitch -Name "vSwitch-PXE-Aislado" `
             -NetAdapterName "Ethernet 2" `
             -AllowManagementOS $true

# 3. Asignar la IP fija 192.168.1.100 al adaptador en Windows 11
New-NetIPAddress -InterfaceAlias "vEthernet (vSwitch-PXE-Aislado)" `
                 -IPAddress 192.168.1.100 `
                 -PrefixLength 24
```

**Paso 2: Crear la máquina virtual VM-1 y fijar la IP en Ubuntu Server con Netplan**

1. En el Administrador de Hyper-V creamos la **VM-1** (Generación 2, con 4 GB de RAM o más, discos virtuales en espejo y conectada al conmutador `vSwitch-PXE-Aislado`). En la pestaña *Seguridad* de la máquina virtual, **quitamos la marca de Habilitar arranque seguro (Secure Boot)** para poder instalar Ubuntu Server sin bloqueos.
2. Una vez instalado Ubuntu Server, entramos a la terminal y editamos el fichero de **Netplan** para dejarle fija la IP `192.168.1.10`:

```yaml
# Archivo: /etc/netplan/00-installer-config.yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    eth0:
      dhcp4: no
      addresses:
        - 192.168.1.10/24
      routes:
        - to: default
          via: 192.168.1.100
      nameservers:
        addresses: [8.8.8.8, 1.1.1.1]
```

3. Guardamos los cambios y los aplicamos ejecutando:

```bash
sudo netplan apply
```

**Paso 3: Instalar el servidor FOG Project dentro de la VM-1**

Para descargar FOG desde internet sin conectar nunca nuestro switch físico a la red del instituto, le añadimos un momento a la `VM-1` un segundo adaptador de red en Hyper-V unido al `Default Switch` (que sale a internet por el Wi-Fi del portátil). Cuando termina la instalación de FOG, borramos ese segundo adaptador y dejamos únicamente la tarjeta aislada `eth0` (`192.168.1.10`):

```bash
# 1. Actualizar Ubuntu e instalar git y herramientas básicas
sudo apt update && sudo apt install -y git tar wget

# 2. Clonar el repositorio oficial de FOG Project en /opt
cd /opt
sudo git clone [https://github.com/FOGProject/fogproject.git](https://github.com/FOGProject/fogproject.git)
cd fogproject/bin

# 3. Lanzar el instalador de FOG
sudo ./installfog.sh
```

Durante las preguntas del instalador en pantalla, contestamos esto:
- **Distribución Linux:** Opción `2` (Ubuntu / Debian).
- **Tipo de instalación:** `N` (Normal Server).
- **Tarjeta de red:** `eth0` (`192.168.1.10`).
- **¿Usar FOG como servidor DHCP?:** `Y` (Sí, para dar IPs automáticas en nuestro switch).
- **Archivo de arranque por red:** `undionly.kpxe` (con soporte en DHCP para placas UEFI con `ipxe.efi`).

**Paso 4: Instalar las librerías de Python en el equipo de gestión**

En nuestro entorno de gestión con Visual Studio Code, abrimos la terminal dentro de la carpeta del proyecto (`Risala_Al_Mansoura`) e instalamos las librerías que usa `tello_agri_system_VF.py`:

```bash
# Instalar librerias para PDF, graficas, codigos QR e IA de Google
pip install fpdf matplotlib google-genai "qrcode[pil]" pillow
```

\newpage

## Manual de configuración/administración.

Para llevar el mantenimiento del sistema en el día a día, el administrador solo tiene que vigilar tres puntos:

**1. Control del rango DHCP (`/etc/dhcp/dhcpd.conf`) y revisión del RAID 1**

En la `VM-1` (`192.168.1.10`), el servicio DHCP tiene que repartir IPs solo entre la `192.168.1.201` y la `192.168.1.210`, respetando las direcciones `.211` y `.212` de los nodos Agro-IoT:

```text
# Extracto de /etc/dhcp/dhcpd.conf en VM-1 (FOG Server)
subnet 192.168.1.0 netmask 255.255.255.0 {
    option subnet-mask 255.255.255.0;
    range dynamic-bootp 192.168.1.201 192.168.1.210;
    default-lease-time 21600;
    max-lease-time 43200;
    next-server 192.168.1.10;
    filename "undionly.kpxe";
}
```

Para comprobar por consola en cualquier momento que el espejo de discos `RAID 1` y los demonios de FOG siguen activos, lanzamos estos dos comandos en Ubuntu:

```bash
# Ver que los dos discos del espejo RAID 1 están activos [UU]
sudo mdadm --detail /dev/md0

# Ver el estado de los demonios DHCP, TFTP y NFS
sudo systemctl status isc-dhcp-server tftpd-hpa nfs-kernel-server
```

**2. Cómo activar la clave de Google Gemini API (o dejar el Motor Local)**

- Si queremos que el script consulte en directo a **Gemini 2.5 Flash** por internet, antes de ejecutarlo ponemos nuestra clave en la terminal:
  - En **Windows (PowerShell):** `$env:GEMINI_API_KEY="tu_clave_secreta_aqui"`
  - En **Linux (Bash):** `export GEMINI_API_KEY="tu_clave_secreta_aqui"`
- Si no ponemos la variable (o si estamos trabajando sin Wi-Fi), el programa usará automáticamente el **`[Motor Local] Aplicando reglas de auditoría técnica CastInnova...`**.
- Además, en la línea 15 de `tello_agri_system_VF.py`, podemos poner `MODO_DEBUG = True` o `False` según queramos ver o esconder en consola los mensajes detallados de validación de gráficas.

**3. Cómo poner al día el stock del taller (`INVENTARIO_CASTINNOVA`)**

Cada vez que compramos o gastamos un repuesto en el taller del CADE Jaén, abrimos `tello_agri_system_VF.py` (líneas 79 a 87) y cambiamos entre `True` (en stock) y `False` (pedir al proveedor):

```python
INVENTARIO_CASTINNOVA = {
    "Pasta térmica K5 Pro": True,
    "Boquillas TeeJet / Hélices Agras": False,
    "Módulo ESP32-WROOM-32U (Conector U.FL)": False,
    "Antena Direccional 8dBi (Wi-Fi / LoRa)": True,
    "Batería OEM Lenovo ThinkPad (57Wh)": False,
    "SSD NVMe Enterprise 1TB (Reserva RAID)": True,
    "Switch SICSOLINK 2.5GbE": True
}
```

**Guía rápida para arreglar fallos habituales (Troubleshooting)**

| Qué problema sale | Por qué suele pasar | Cómo lo solucionamos rápido |
| :--- | :--- | :--- |
| El PC cliente no coge IP por PXE | Demonio DHCP parado en la VM-1 | En la VM-1: `sudo systemctl restart isc-dhcp-server` |
| Sale fallo `TFTP Open Timeout` | Cortafuegos tapando el puerto 69 | En la VM-1: `sudo ufw allow 69/udp` y reiniciar `tftpd-hpa` |
| Python avisa `Falta 'fpdf'` | Faltan librerías en ese ordenador | En terminal: `pip install fpdf matplotlib qrcode[pil]` |
| Sale `[Motor Local]` en consola | Sin Wi-Fi o sin `GEMINI_API_KEY` | Es normal; si se quiere nube, exportar antes `$env:GEMINI_API_KEY` |

## Manual de usuario.

Para usar el sistema en el día a día del taller no hace falta tocar nada de programación; cualquier técnico puede hacerlo siguiendo estos 4 pasos:

1. **Mirar los cables del switch:**
   Comprobar que al switch **SICSOLINK** solo están conectados el cable de nuestro adaptador USB-C y los cables de los ordenadores que vamos a clonar (nunca enchufar ahí un cable de red de la pared del instituto).
2. **Arrancar un PC por red (si queremos instalarle el sistema con FOG):**
   Encender el ordenador cliente, pulsar `F12` al arrancar para elegir **LAN / PXE IPv4** y seleccionar la imagen en el menú de **FOG Project**.
3. **Ejecutar el generador de auditorías e informes PDF:**
   Abrir la terminal en Visual Studio Code dentro de la carpeta `Risala_Al_Mansoura` y lanzar el programa:

```powershell
python tello_agri_system_VF.py
```

4. **Recoger los 5 informes PDF y los archivos CSV:**
   Esperar unos segundos a que salga en pantalla la línea final:
   `=== Auditoría Global Finalizada: 5/5 Reportes Empresariales Generados ===`
   Con eso ya tenemos listos en la carpeta los **5 informes en PDF** para imprimir o enviar al cliente y los **5 archivos CSV** para abrirlos en Excel.

\newpage

# Evaluación del proyecto

## Grado de cumplimiento de los objetivos fijados.

Echando la vista atrás a lo que quería montar cuando empecé y viendo cómo funciona todo ahora mismo, **he cumplido el 100% de los objetivos del proyecto**:

- **Red PXE a 2.5 Gbps rápida y totalmente aislada:** Conseguí levantar FOG Project en Ubuntu Server 26.04 LTS dentro de Hyper-V (`192.168.1.10`) y sacarlo por el adaptador USB-C de `2.5 Gbps` al switch físico SICSOLINK, clonando equipos a `2.45 Gbps` sin tocar en ningún momento la red del instituto.
- **Auditoría completa de los 5 nodos de la red:** El programa `tello_agri_system_VF.py` revisa de principio a fin tanto la parte Agro-IoT (el dron de fumigación en la `.211` y la sonda de olivar ESP32 en la `.212`) como la parte informática (el portátil ThinkPad en la `.203`, la estación HP ProDesk en la `.201` y el servidor Linux en RAID 1 en la `.10`).
- **Inteligencia Artificial bien integrada y con plan B local:** La consulta a `gemini-2.5-flash` es segura porque lee la clave desde el sistema operativo, y gracias al motor de reglas local el programa nunca te deja tirado aunque trabajes en un sitio sin internet.
- **Informes PDF listos para trabajar en la calle:** Los 5 reportes PDF salen a la primera con su tabla técnica, su gráfica doble validada (`ax1` y `ax2`), su cruce con el stock real de mi almacén en CADE Jaén y su código QR.

**Tabla de balance final de objetivos**

| Bloque del proyecto | Qué me propuse hacer | Qué he conseguido en las pruebas | Resultado |
| :--- | :--- | :--- | :--- |
| **1. Servidor PXE 2.5G** | Clonar por red sin tocar el DHCP de clase | Switch 2.5G + FOG clonando a `2.45 Gbps` | **100% Cumplido** |
| **2. Nodos Agro-IoT** | Detectar averías en dron y sonda de olivar | Caza el calor en `ESC #2` (`82 °C`) y pérdida `MQTT` | **100% Cumplido** |
| **3. Nodos IT y Server** | Revisar portátil, estación PXE y RAID 1 | Detecta batería al `58%` y valida `RAID 1 [UU]` | **100% Cumplido** |
| **4. Motor IA y PDFs** | Sacar tablas CSV e informes PDF con QR | `5/5 CSV` y `5/5 PDF` generados sin errores | **100% Cumplido** |

## Propuesta de modificaciones o ampliaciones futuras del sistema implementado.

Como la base de red y la clase `CastInnovaDiagnostics` en Python ya funcionan de forma muy sólida, el sistema se puede mejorar en el futuro con cuatro ideas muy claras:

1. **Tomar las lecturas en vivo por red usando `SSH`, `SNMP` y un broker `MQTT`:**
   Cambiar los perfiles cargados en la lista `dispositivos` para que el script entre por `SSH` al servidor Linux a leer en vivo la salida de `mdadm --detail`, consulte la batería del portátil por red con `psutil/WMI` y reciba los datos de la sonda ESP32 en directo instalando `Mosquitto MQTT` en la `VM-1`.
2. **Detectar fallos por vídeo con la cámara del dron (`OpenCV`):**
   Meter la librería `OpenCV` en Python para analizar la imagen de la cámara del dron y detectar por colores si hay una hilera de olivos seca o si hay un LED rojo de alarma encendido en un rack de servidores.
3. **Montar una pantalla web en el taller (Dashboard con Flask o FastAPI):**
   Crear una página web sencilla en la máquina de gestión para ver las gráficas de los 5 nodos en vivo desde un monitor o desde el móvil y descargar los PDFs con un clic.
4. **Conectar el stock del script con mi programa de facturación (Odoo):**
   En mi empresa uso **Odoo** para llevar las facturas y presupuestos. Sería muy práctico unir la función `verificar_inventario()` con la base de datos de Odoo para que, cada vez que salga `SOLICITADO A PROVEEDOR MAYORISTA` (como con la batería de 57Wh del ThinkPad), se cree solo el borrador del presupuesto para el cliente.

\newpage

## Valoración personal global del proyecto.

Hacer este proyecto ha sido lo más completo de todo el ciclo de **ASIR**, porque me ha permitido unir en una misma mesa de trabajo lo que estudiamos en el instituto con mi experiencia real trabajando en la calle como técnico autónomo en *CastInnova Informática* y como piloto de drones certificado por AESA (`A1/A3`).

En los ejercicios normales de clase casi siempre vemos cada cosa por su lado: un día haces una práctica de Linux, otro día haces subredes en un papel y otro día programas un script corto en Python. Pero al montar esta plataforma he tenido que hacer que todo funcione junto de verdad: lograr que Hyper-V saque el servidor FOG por un adaptador USB-C de `2.5 Gbps` hacia un switch físico sin pisar la red del centro, lidiar con baterías usadas que se agotan rápido, arreglar fallos de codificación de caracteres en `FPDF` y programar un motor que siga generando informes aunque se corte el acceso a internet.

La mayor lección que me llevo de este trabajo es que **un técnico de sistemas hoy en día no puede quedarse solo en cambiar piezas o solo en tirar cables**. Cuando sabes unir el diagnóstico físico del hardware con redes rápidas a `2.5 Gbps`, servidores Linux bien configurados y tus propias herramientas en Python apoyadas en Inteligencia Artificial, multiplicas tu capacidad de trabajo y das un servicio muchísimo más serio y profesional.

# Bibliografía

- **FOG Project.** (2026). *Documentación Oficial de Instalación, Administración PXE y Clonación Multicast*. Recuperado de: <https://docs.fogproject.org/>
- **Google Cloud.** (2026). *Gemini API REST Documentation & Python SDK (`google-genai`)*. Recuperado de: <https://ai.google.dev/docs>
- **Python Software Foundation.** (2026). *Documentación Oficial de Python 3 (Librerías: `os`, `socket`, `threading`, `csv`, `logging`)*. Recuperado de: <https://docs.python.org/3/>
- **Matplotlib & FPDF Documentation.** (2026). *Guía de creación de gráficos con backend `Agg` y documentos PDF en Python*. Recuperado de: <https://matplotlib.org/stable/index.html>
- **Ryze Tech / DJI.** (2020). *Tello SDK 2.0 User Guide & Documentación técnica de sistemas agrícolas DJI*. Recuperado de: <https://www.ryzerobotics.com/tello/downloads>
- **I.E.S. Virgen del Carmen (Departamento de Informática).** (2026). *Markdown explicado desde cero y Guía del Proyecto Intermodular ASIR*. Documentación interna de clase.
- **Microsoft Learn.** (2026). *Virtualización con Hyper-V en Windows 11 Pro y uso de PowerShell*. Recuperado de: <https://learn.microsoft.com/es-es/virtualization/hyper-v-on-windows/>
- **Canonical Ubuntu.** (2026). *Ubuntu Server LTS Documentation — Configuración de red con Netplan y gestión de RAID con `mdadm`*. Recuperado de: <https://ubuntu.com/server/docs>
- **Agencia Estatal de Seguridad Aérea (AESA) / EASA.** (2026). *Certificado Oficial de Piloto a Distancia en Categoría Abierta A1/A3 (ID: ESP-RP-000000159964 — CSV: AESASGEEPGEE0000M25G97VCCG8KDA)*. Verificable en: <https://sede.seguridadaerea.gob.es>