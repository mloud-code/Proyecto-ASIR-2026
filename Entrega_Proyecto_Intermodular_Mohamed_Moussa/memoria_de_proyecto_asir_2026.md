---
title: "Plataforma de Mantenimiento: PXE e IA Cloud"
subtitle: "I.E.S. Virgen del Carmen - Proyecto Intermodular ASIR"
author: "Mohamed Moussa"
date: "2ASIR B (2026-2027)"
lang: es
titlepage: true
titlepage-color: "1e3d59"
titlepage-text-color: "FFFFFF"
titlepage-logo: "docs_img/LOGO.png"
toc: true
toc-own-page: true
toc-depth: 3
numbersections: true
fontsize: 11pt
linestretch: 1.25
geometry: "top=2.3cm, bottom=2.3cm, left=2.2cm, right=2.2cm"
head-left: "Plataforma de Mantenimiento e IA"
head-right: " "
foot-left: "Mohamed Moussa"
foot-right: "2ASIR B (2026-2027)"
header-includes:
  - \usepackage{xurl}
  - \setlength{\emergencystretch}{3em}
---

\newpage

# Definición y justificación

## Breve descripción del Proyecto.

En este proyecto he montado una plataforma práctica de mantenimiento informático para el trabajo diario de un taller técnico o un aula. El sistema une dos tareas habituales de un técnico de sistemas: instalar sistemas operativos por red con **FOG Project** (arranque PXE) y revisar el estado de los equipos con un script en **Python** (`tello_agri_system_VF.py`) apoyado en la API libre de **Google Gemini**.

Para evitar comprar servidores dedicados, uso mi portátil **Lenovo ThinkPad T14s** con **Hyper-V** y una máquina virtual con **Ubuntu Server 26.04 LTS** (`192.168.1.10`) conectada a un switch físico **SICSOLINK** de `2.5 Gbps` totalmente separado de la red del instituto. El script evalúa 5 nodos técnicos (equipos informáticos y perfiles simulados de Agro-IoT), consulta Gemini o aplica reglas locales sin internet, revisa el stock de mi taller (*CastInnova Informática*, CADE Jaén) y genera 5 archivos CSV y 5 informes PDF con gráficas y código QR.

Para las pruebas reales por Wi-Fi con el dron físico **DJI Tello** (`192.168.10.0/24`), he añadido aislamiento con el firewall de Windows, un script de pruebas UDP (`tello_udp_test.py`) que guarda los registros en la carpeta `queue`, y una cola automática (`procesar_cola_gemini.py` con **Task Scheduler**) que los envía a Gemini al recuperar la conexión. Todo el código está en GitHub: [https://github.com/mloud-code/Proyecto-ASIR-2026](https://github.com/mloud-code/Proyecto-ASIR-2026)

\newpage

## Finalidad y rendimiento deseado.

El objetivo principal es aplicar en un solo sistema real lo aprendido en **ASIR**: virtualización, redes locales, servicios Linux (DHCP, TFTP, NFS), seguridad con firewall y programación en Python.

Antes de montar el laboratorio me puse cuatro metas claras:

1. Separar por completo mi servidor DHCP de la red del *I.E.S. Virgen del Carmen*, para que ningún equipo del centro reciba direcciones de mi red de pruebas.
2. Superar la velocidad habitual de `100 Mbps` o `1 Gbps` en despliegues por red usando el adaptador USB-C de `2.5 Gbps`, cables Cat6a y el switch SICSOLINK.
3. Evitar que los scripts de Python se detengan si no hay internet en clase o si el portátil está aislado durante pruebas del DJI Tello, combinando reglas locales con la cola en `queue`.
4. Generar los 5 informes PDF y los 5 CSV en menos de 15 segundos, comprobando antes que ninguna gráfica salga vacía (`4 series en ax1, 4 en ax2`).

Para comprobar el rendimiento comparé los mínimos previstos con los resultados obtenidos en las pruebas del laboratorio y en los perfiles del motor de auditoría:

| Parámetro | Mínimo buscado | Resultado obtenido | Forma de comprobación |
| :--- | :--- | :--- | :--- |
| **Latencia de red y servicios Linux** | Menos de `5 ms` | Entre `0.3 ms` y `1.1 ms` | `ping` a `192.168.1.10` y `systemctl status` |
| **Velocidad de red PXE** | `1.0 Gbps` | Hasta `2.45 Gbps` (enlace 2.5G) | Prueba por cable Cat6a y perfil Nodo 4 |
| **Aviso de calor en dron** | Cortar a `75 °C` | Detecta `82 °C` en `ESC #2` | Regla de temperatura en el perfil del Nodo 1 |
| **Aviso de batería baja** | Avisar bajo `70%` | Detecta batería al `58%` | Lectura ACPI (`33.1 Wh` de `57.0 Wh`) en Nodo 3 |
| **Control de gráficas** | 0 gráficas vacías | `4 series en ax1 y 4 en ax2` | Contador automático en `matplotlib` |
| **Tiempo para 5 PDFs** | Menos de 30 segundos | Unos 10 segundos | Consola de VS Code y `CastInnova_Debug.log` |

\newpage

## Servicios que cumplirá el sistema una vez implantado.

Una vez montada y encendida, la plataforma ofrece cinco servicios principales:

- **Asignación de IPs y arranque PXE (DHCP y TFTP en VM-1):** El servidor Ubuntu (`192.168.1.10`) entrega una IP del rango `192.168.1.201` a `192.168.1.210` a los PCs conectados al switch y envía por TFTP el archivo de arranque (`undionly.kpxe` en BIOS o `ipxe.efi` en UEFI).
- **Clonación rápida de equipos (FOG Project):** Permite capturar la imagen de un equipo ya configurado y copiarla por red (NFS y HTTP) a varios ordenadores mediante el enlace de `2.5 Gbps`.
- **Auditoría técnica de 5 nodos (IT y Agro-IoT):** El script `tello_agri_system_VF.py` analiza 5 escenarios (dron agrícola, sonda ESP32 de olivar, portátil de cliente, estación FOG y servidor Linux) y detecta fallos de temperatura, pérdida de paquetes o desgaste de batería.
- **Diagnóstico con Gemini API, modo local y cola automática:** Envía los datos por HTTPS al modelo **`gemini-2.5-flash`**. Si no hay internet o el portátil está aislado en la red Wi-Fi del DJI Tello (`192.168.10.0/24`), trabaja el **Motor de Auditoría CastInnova** en local, `tello_udp_test.py` guarda los registros en `queue` y `procesar_cola_gemini.py` los procesa en cuanto vuelve internet.
- **Control de stock e informes PDF con código QR:** Comprueba el diccionario `INVENTARIO_CASTINNOVA` para indicar qué piezas hay en el taller (`EN STOCK - Almacén CADE Jaén`) y cuáles hay que pedir (`SOLICITADO A PROVEEDOR MAYORISTA`), e incluye un código QR en cada PDF.

## Evaluación de diversas soluciones alternativas.

Antes de elegir el montaje definitivo, comparé varias alternativas y descarté las que no encajaban por precio, seguridad o recursos de mi portátil.

Como piloto certificado de drones (A1/A3), descarté usar un dron agrícola real como el *DJI Agras T20* y sensores de suelo industriales en el centro porque tienen un coste muy alto y la ley no permite volar drones pesados dentro de un edificio. Compré únicamente un **DJI Tello** de segunda mano (47,50 EUR) para hacer pruebas reales de conexión UDP y batería, mientras que los datos del dron agrícola y de la sonda de olivar ESP32 se simulan por software en Python sin riesgos ni gasto extra.

Para instalar sistemas operativos, descarté ir ordenador por ordenador con una memoria USB porque lleva demasiado tiempo en talleres y aulas; **FOG Project** automatiza la tarea por red. En virtualización elegí **Microsoft Hyper-V** frente a VirtualBox porque viene incluido en Windows 11 Pro, gasta menos RAM y mantuvo estable el adaptador USB-C de `2.5 Gbps`. Por último, descarté ejecutar una IA local pesada como *Ollama* porque mi ThinkPad T14s tiene 16 GB de RAM y ya mueve Windows 11 y la máquina virtual; la **API libre de Gemini** con motor local de respaldo evita sobrecargar el portátil.

| Parte del sistema | Opción descartada | Opción elegida | Motivo |
| :--- | :--- | :--- | :--- |
| **Virtualización** | VirtualBox / VMware | **Microsoft Hyper-V** | Incluido en Windows 11 Pro y estable con USB 2.5G. |
| **Instalación de sistemas** | Memoria USB equipo por equipo | **FOG Project (Linux)** | Software libre, rápido por red y válido para Windows y Linux. |
| **Pruebas Dron e IoT** | Dron agrícola y sensores físicos | **DJI Tello + Simulación Python** | Seguro y barato en interior; perfiles de campo simulados. |
| **Motor de IA** | IA local pesada (Ollama) | **Gemini API + Motor Local** | No carga la RAM del portátil y funciona también sin internet. |
| **Red de pruebas** | Red del aula (100M / 1G) | **Switch 2.5G Aislado** | Evita conflictos DHCP con el centro y mejora la velocidad. |

## Justificación de la solución elegida.

Elegí **Hyper-V + Ubuntu Server con FOG + Switch SICSOLINK 2.5G + Python con Gemini API** por cuatro motivos prácticos:

- **Bajo coste:** Usando mi portátil, software libre y la API libre de Gemini (`0,00 EUR`), solo he gastado **137,50 EUR** en hardware.
- **Integra los contenidos de ASIR:** Une hardware, redes a `2.5 Gbps`, servicios Linux, reglas de firewall en Windows y scripts en Python.
- **Funciona con y sin internet:** Si falta conexión o se activa el firewall para aislar el DJI Tello, el sistema sigue trabajando en local y envía la cola `queue` cuando vuelve internet.
- **Aplicación real en Jaén:** Combinar soporte informático con mantenimiento de drones agrícolas y sensores de olivar encaja con las necesidades de empresas y cooperativas de la provincia.

\newpage

# Planificación

## Estructura general del proyecto.

La infraestructura está organizada en cuatro bloques para separar la red de pruebas de la red del instituto:

![Esquema Técnico de Arquitectura](docs_img/Esquema_Proyecto_Mohamed_Moussa_1.png)

El primer bloque es el portátil **Lenovo ThinkPad T14s** con Windows 11 Pro e **Hyper-V**. Dentro funciona la máquina virtual **VM-1** (`Ubuntu Server 26.04 LTS`, IP `192.168.1.10`) con FOG Project, DHCP, TFTP, NFS y discos en `mdadm RAID 1`. En el esquema dejé previstas dos direcciones extra de gestión (`192.168.1.11` para una futura `VM-2` de monitorización y `192.168.1.20` como reserva del host), pero en el montaje actual todo el control corre directamente desde Windows 11 usando la interfaz del adaptador USB-C (`192.168.1.100`) para ahorrar RAM.

El segundo bloque es la red física aislada a `2.5 Gbps`: el adaptador **AISENS A109-0710** se une mediante cable **UTP Cat6a** al switch **SICSOLINK G6402BF** (4 puertos RJ45 de 2.5G y 2 puertos SFP+ de 10G).

El tercer bloque son los equipos auditados: los ordenadores por cable en el switch (`192.168.1.201` a `.203`) y los dos perfiles Agro-IoT simulados en el plan de red (`192.168.1.211` y `.212`). Aparte, para las pruebas físicas por Wi-Fi con el dron DJI Tello se usa su subred de fábrica (`192.168.10.0/24`, IP del dron `192.168.10.1`).

El cuarto bloque es la conexión HTTPS (puerto `443`) con **Google Gemini API (`gemini-2.5-flash`)** cuando el portátil tiene acceso a internet.

**Tabla de direccionamiento IP y MAC (Red `192.168.1.0/24` y pruebas Wi-Fi Tello)**

| Equipo / Nodo | Dirección IP | Dirección MAC / Interfaz | Estado y función |
| :--- | :--- | :--- | :--- |
| **Servidor Core (Nodo 5)** | `192.168.1.10` | `90:1B:0E:5B:31:A1` | Activo en VM-1: FOG PXE, DHCP, TFTP, NFS y RAID 1 |
| **VM-2 Gestión (Planificada)** | `192.168.1.11` | Hyper-V vSwitch | Reservada en el esquema para futura ampliación |
| **Reserva Gestión Host** | `192.168.1.20` | Interfaz Gestión | Reservada en el plan IPAM |
| **Host Windows (AISENS USB-C)** | `192.168.1.100` | USB-C 3.2 a 2.5GbE | Activo: enlace físico al switch, VS Code y Python |
| **Estación FOG (Nodo 4)** | `192.168.1.201` | `00:1A:2B:3C:4D:5E` | PC cliente PXE y perfil auditado en Python |
| **Cliente PC 2 (Aula)** | `192.168.1.202` | Cable Cat6 (Puerto 2) | Segundo PC para probar arranque PXE |
| **Portátil Cliente (Nodo 3)** | `192.168.1.203` | `F8:E4:3B:2A:1C:7D` | Perfil portátil ThinkPad (batería ACPI y CPU) |
| **Dron Agrícola (Nodo 1)** | `192.168.1.211` | `60:60:1F:A3:B2:C1` | Perfil simulado dron agrícola (bomba y calor ESC) |
| **Sonda Olivar (Nodo 2)** | `192.168.1.212` | `A4:CF:12:8B:7C:6D` | Perfil simulado sonda ESP32 (humedad y MQTT) |
| **DJI Tello (Prueba física)** | `192.168.10.1` | Red Wi-Fi `TELLO-XXXXXX` | Pruebas reales por UDP en subred `192.168.10.0/24` |

Reservar `.10` a `.100` para infraestructura, `.201` a `.210` para DHCP dinámico y desde `.211` para nodos IoT evita conflictos de direcciones IP.

**Tabla de puertos de red**

| Protocolo | Puerto | Origen | Destino | Uso |
| :--- | :--- | :--- | :--- | :--- |
| **UDP** | `67 / 68` | PCs Cliente | `192.168.1.10` | Servicio `isc-dhcp-server` (IP en arranque PXE) |
| **UDP** | `69` | PCs Cliente | `192.168.1.10` | Servicio `tftpd-hpa` (Descarga de `undionly.kpxe`) |
| **TCP/UDP** | `2049` | PCs Cliente | `192.168.1.10` | Servicio `nfs-kernel-server` (Volcado de imagen) |
| **TCP** | `80 / 443` | Navegador | `192.168.1.10` | Panel web de FOG Project |
| **UDP** | `8889` | Script Python (PC) | Dron (`192.168.10.1`) | Envío de órdenes al DJI Tello |
| **UDP** | `8890` | Dron (`192.168.10.1`) | Script Python (PC) | Recepción de telemetría y estado del Tello |
| **TCP** | `1883` | Sonda ESP32 | Gestión / Broker | Envío de lecturas por MQTT (perfil simulado) |
| **TCP** | `443` | Script Python | Google Gemini | Consulta HTTPS a `gemini-2.5-flash` |

\newpage

## Documentación técnica necesaria.

Para realizar todo el proyecto me apoyé en cuatro grupos de documentos:

- El esquema de red y la tabla IPAM para mantener las mismas direcciones IP y MAC en Ubuntu Server y en Python.
- La documentación de Ubuntu Server y FOG Project para configurar **Netplan**, la matriz **`mdadm RAID 1`** y `/etc/dhcp/dhcpd.conf` (BIOS y UEFI).
- El manual **Tello SDK 2.0** (puertos UDP `8889` y `8890`), además de referencias técnicas de sondas agrícolas ESP32, variadores `ESC` y baterías ACPI para construir perfiles de simulación realistas.
- Las guías de librerías de Python (`google-genai`, `matplotlib`, `fpdf`, `qrcode`) y comandos PowerShell de Windows Firewall y Task Scheduler.

## Fases de ejecución.

Organicé las **40 horas** de trabajo en **5 fases** seguidas, revisando cada fase antes de empezar la siguiente:

1. **Fase 1 (6 horas):** Plan de IPs, activación de Hyper-V en Windows 11 Pro, conexión del adaptador AISENS al switch SICSOLINK con cables Cat6a y creación del conmutador virtual aislado.
2. **Fase 2 (10 horas):** Instalación de Ubuntu Server 26.04 LTS en `VM-1` (`192.168.1.10`), creación del `RAID 1`, configuración de Netplan, instalación de FOG Project y pruebas de arranque PXE.
3. **Fase 3 (6 horas):** Pruebas físicas con el DJI Tello, medidas frente a interferencias en `2.4 GHz`, creación de la regla de firewall en Windows para `192.168.10.0/24` y definición de los 5 perfiles de auditoría.
4. **Fase 4 (12 horas):** Programación de `tello_agri_system_VF.py` (Gemini API, motor local, stock, gráficas y PDF/QR), `tello_udp_test.py` y `procesar_cola_gemini.py` con Task Scheduler para `queue`, `processed` y `reports`.
5. **Fase 5 (6 horas):** Batería de pruebas completa, verificación de los CSV y PDFs, subida a GitHub y redacción de esta memoria en Markdown exportada con Pandoc.

| Fase | Tareas principales | Horas | Resultado |
| :--- | :--- | :--- | :--- |
| **Fase 1: Red y Hyper-V** | Tabla IPAM, switch 2.5G y `vSwitch` en USB-C | 6 h | Red física `192.168.1.0/24` aislada |
| **Fase 2: Servidor PXE** | VM-1 Ubuntu, Netplan, `RAID 1` y FOG Project | 10 h | Servidor PXE listo para arrancar clientes |
| **Fase 3: Dron y Firewall** | Pruebas físicas Tello UDP y regla `192.168.10.0/24` | 6 h | Pruebas físicas documentadas y 5 perfiles definidos |
| **Fase 4: Python, IA y Cola** | Scripts de auditoría, prueba UDP y cola Gemini | 12 h | Generación de informes y cola automática funcionando |
| **Fase 5: Pruebas y Memoria** | Test final, capturas, GitHub y PDF de memoria | 6 h | 5 reportes PDF validados y memoria terminada |
| **TOTAL PROYECTO** | **Trabajo completo** | **40 h** | **Plataforma probada y documentada** |

\newpage

## Recursos a utilizar, con presupuesto detallado:

A continuación detallo el coste real del proyecto dividido en recursos humanos, hardware y software.

### Humanos.

- **Técnico Superior Administrador de Sistemas (ASIR) y Piloto de Drones certificado por AESA/EASA (Categoría Abierta A1/A3, ID: `ESP-RP-000000159964`):** 40 horas de trabajo técnico (redes, servidores, programación en Python y pruebas), calculadas a una tarifa de taller de **25,00 EUR/hora**.
- **Subtotal Recursos Humanos:** **1.000,00 EUR**

### Hardware.

He usado mi portátil de trabajo como host y solo he comprado el material de red `2.5 Gbps` y el dron de segunda mano para pruebas físicas:

- **Dron DJI Tello (Segunda mano para pruebas):** **47,50 EUR**
- **Portátil Host Lenovo ThinkPad T14s (AMD Ryzen PRO, 16 GB RAM, 1 TB NVMe):** **0,00 EUR** *(Equipo propio).*
- **Switch Multi-Gigabit SICSOLINK G6402BF (4 puertos 2.5G RJ45 + 2 SFP+ 10G):** **45,00 EUR**
- **Adaptador AISENS A109-0710 (USB-C 3.2 a 2.5 Gbps) y cables UTP Cat6a:** **45,00 EUR**
- **Subtotal Hardware:** **137,50 EUR**

### Software.

Todos los programas y sistemas utilizados vienen con el portátil o son herramientas libres y gratuitas:

- **Sistema Operativo Host (Windows 11 Pro con Hyper-V):** **0,00 EUR** *(Licencia OEM del portátil).*
- **Sistema Operativo Servidor (Ubuntu Server 26.04 LTS):** **0,00 EUR** *(Software libre GPL).*
- **Plataforma de Clonación PXE (FOG Project):** **0,00 EUR** *(Software libre Open Source).*
- **Herramientas de Desarrollo (Python 3, VS Code, Git, Pandoc, MiKTeX):** **0,00 EUR** *(Gratuitas).*
- **Motor de Inteligencia Artificial (Google Gemini API `gemini-2.5-flash`):** **0,00 EUR** *(API libre de Google).*
- **Subtotal Software:** **0,00 EUR**

| Partida | Detalle | Cantidad | Coste Total (EUR) |
| :--- | :--- | :--- | :--- |
| **1. Recursos Humanos** | Técnico ASIR / Piloto A1/A3 (`ESP-RP-000000159964`) | 40 horas (25 EUR/h) | 1.000,00 EUR |
| **2. Hardware PoC Dron** | Dron DJI Tello (segunda mano) | 1 unidad | 47,50 EUR |
| **3. Hardware de Red 2.5G** | Switch SICSOLINK 2.5G + Adaptador AISENS + Cat6a | 1 lote | 90,00 EUR |
| **4. Equipos de Cómputo** | Portátil Lenovo ThinkPad T14s y PCs de pruebas | Propios | 0,00 EUR |
| **5. Software y Gemini API** | Hyper-V, Ubuntu, FOG, Python, FPDF y API libre | Licencias y API libre | 0,00 EUR |
| **COSTE TOTAL PROYECTO** | **Coste total del proyecto** | **-** | **1.137,50 EUR** |

En un taller, instalar y revisar manualmente 15 equipos suele llevar unas 15 horas. Con la red PXE a `2.5 Gbps` y la creación automática de informes en Python el tiempo baja a menos de una hora, por lo que el coste de **1.137,50 EUR** se recupera rápido trabajando con varios equipos.

\newpage

## Criterios de calidad y seguridad.

Durante todo el trabajo he aplicado medidas concretas de calidad de código, seguridad de red y seguridad física:

- **Calidad y control de errores en Python:** `tello_agri_system_VF.py` comprueba al principio si están instaladas las librerías (`fpdf`, `matplotlib`, `qrcode`, `google-genai`) y muestra qué comando `pip install` falta si hay error. También fija `logging.basicConfig(level=logging.ERROR)` para que `CastInnova_Debug.log` no se llene de avisos de otras librerías y limpia caracteres inválidos (`/\?%*:|"<>()`) antes de guardar cada PDF.
- **Seguridad en redes y gestión de claves:** La red PXE funciona aislada en el switch físico SICSOLINK. En las pruebas Wi-Fi del DJI Tello se activa una regla de firewall en Windows que bloquea tráfico saliente externo fuera de `192.168.10.0/24` (respetando loopback y broadcast DHCP) y se desactiva la reconexión automática a otras redes Wi-Fi. La clave `GEMINI_API_KEY` nunca se escribe en el código fuente; se lee desde el sistema con `os.environ.get("GEMINI_API_KEY", "")`.
- **Seguridad física:** El DJI Tello vuela siempre con protectores de hélices y envío automático de `land` en el bloque `finally` ante cualquier fallo o parada con `Ctrl + C`. En el servidor FOG las imágenes se guardan en una matriz espejo `mdadm RAID 1`, y el script avisa cuando un variador `ESC` supera `75 °C`.

| Riesgo | Nivel | Medida aplicada |
| :--- | :--- | :--- |
| **Conflicto DHCP con la red del aula** | Muy Alto | Switch físico separado y `vSwitch` unido solo al USB-C. |
| **Interferencias `2.4 GHz` o cambio de Wi-Fi** | Alto | Apagar Bluetooth/Wi-Fi cercano, quitar auto-conexión y bloquear salidas fuera de `192.168.10.0/24`. |
| **Subir la clave API a GitHub por error** | Alto | Leer la clave solo desde la variable de entorno `GEMINI_API_KEY`. |
| **Sin internet durante pruebas o aislamiento** | Medio | Motor Local de respaldo y cola automática en `queue` al volver internet. |
| **Gráfica vacía en un PDF** | Medio | Comprobación automática de `4 series en ax1 y 4 en ax2`. |
| **Rotura de disco en el servidor FOG** | Medio | Matriz espejo `mdadm RAID 1 (/dev/md0)`. |

## Normativa aplicable.

El proyecto tiene en cuenta las siguientes leyes y estándares técnicos vigentes en España y la Unión Europea:

- **Normativa de Drones AESA / EASA (Reglamento de Ejecución UE 2019/947 y Real Decreto 517/2024):** Tengo el certificado oficial de piloto a distancia en categoría abierta (**A1/A3**) emitido por AESA con ID **`ESP-RP-000000159964`** (válido hasta el `04/09/2031`, CSV: `AESASGEEPGEE0000M25G97VCCG8KDA`). Por normativa, un dron agrícola pesado no puede volarse en interiores ni en zona urbana sin permisos específicos; por eso las pruebas reales en sala se hacen con el DJI Tello (80 gramos con protectores) y el escenario agrícola (*DJI Agras T20*) se modela en el script.
- **Protección de Datos (RGPD UE 2016/679 y Ley Orgánica 3/2018, LOPDGDD):** El sistema no graba imágenes de personas ni guarda nombres, DNI ni datos personales. Los archivos CSV, PDF y las consultas a Gemini contienen solo datos técnicos de máquinas (IPs de laboratorio, direcciones MAC, temperaturas y estado del hardware).
- **Estándar técnico de cableado (IEEE 802.3bz - 2.5GBASE-T):** Aunque no es una ley, las conexiones entre el adaptador AISENS, el switch SICSOLINK y los equipos cliente siguen este estándar usando cables **UTP Cat6 y Cat6a** para mantener los `2.5 Gbps`.

\newpage

# Ejecución/Simulación

## Elaboración de la documentación técnica.

El trabajo técnico se divide en tres partes: el servidor PXE en Hyper-V, el aislamiento de red y cola automática para pruebas con el DJI Tello, y el motor de informes `tello_agri_system_VF.py`.

**1. Red en Hyper-V y Servidor Core (VM-1)**

En mi portátil Lenovo ThinkPad T14s (Windows 11 Pro) creé el conmutador virtual externo `vSwitch-PXE-Aislado` unido únicamente al adaptador `Realtek USB 2.5GbE` (AISENS). Sobre él instalé la máquina virtual `VM-1` (**Ubuntu Server 26.04 LTS**, IP fija `192.168.1.10`) con:

- Almacenamiento en espejo **`mdadm RAID 1 (/dev/md0)`** con sus dos discos activos (`[UU]`).
- Servicios de **FOG Project**: `isc-dhcp-server` (rango `.201` a `.210`), `tftpd-hpa` (arranque por red) y `nfs-kernel-server` (clonación de imágenes).

**2. Aislamiento del DJI Tello y envío automático al volver internet (`tello_udp_test.py` y `procesar_cola_gemini.py`)**

Cuando pruebo el DJI Tello en una habitación, conecto el portátil a su Wi-Fi (`192.168.10.0/24`) y activo la regla de firewall en Windows para bloquear cualquier tráfico saliente externo. Como el equipo queda sin internet mientras dura la prueba, organicé el flujo en tres carpetas dentro de `Risala_Al_Mansoura`:

1. Durante la prueba sin internet, el script `tello_udp_test.py` envía las órdenes UDP al dron (`192.168.10.1:8889`), espera confirmación `ok` y guarda el registro completo de la sesión en la carpeta `queue`.
2. Al terminar el vuelo, desactivo la regla de firewall y el portátil vuelve a tener conexión a internet.
3. Una tarea programada en **Windows Task Scheduler** ejecuta cada 2 minutos el script `procesar_cola_gemini.py` en segundo plano con `pythonw.exe`. Si encuentra archivos en `queue` y comprueba acceso TCP al puerto `443` de `generativelanguage.googleapis.com`, envía cada archivo a `gemini-2.5-flash`, guarda el diagnóstico en `reports` y mueve el archivo original a `processed` para no repetirlo.

**3. Funcionamiento interno de `tello_agri_system_VF.py`**

La lógica de generación de informes está dentro de la clase **`CastInnovaDiagnostics`**. Para cada uno de los 5 perfiles cargados en la lista `dispositivos`, sigue este recorrido:

```text
+--------------------------------------------------------------------+
| FLUJO DEL MOTOR DE AUDITORIA: tello_agri_system_VF.py              |
+--------------------------------------------------------------------+
  [1. Ticket]          -> Crea referencia unica (TKT-AAMM-N0X) y
       |                  limpia nombres de archivo para CSV y PDF.
       v
  [2. Telemetria]      -> Si el nodo es 'dron', ejecuta un Thread
       |                  (_vuelo_simulado) con datos de bomba y ESC.
       v
  [3. Motor Hibrido]   -> ¿Hay GEMINI_API_KEY y conexion a internet?
       |                  |-- SI: Consulta HTTPS a Gemini 2.5 Flash.
       |                  +-- NO: Aplica Motor Local CastInnova.
       v
  [4. Stock Taller]    -> Consulta INVENTARIO_CASTINNOVA para marcar
       |                  repuestos en stock o pendientes de pedido.
       v
  [5. Graficas]        -> Genera 2 graficas con Matplotlib (ax1, ax2)
       |                  y valida las 4 series antes de exportar.
       v
  [6. Exportacion]     -> Guarda el archivo .CSV (Excel) y genera el
                          informe .PDF en A4 con su codigo QR.
+--------------------------------------------------------------------+
```

**Separación entre pruebas reales en hardware y perfiles simulados en Python**

Para distinguir claramente qué se probó en equipos físicos y qué parte usa datos simulados dentro de `tello_agri_system_VF.py`:

- **Pruebas reales en hardware:** Montaje de Hyper-V, servidor Ubuntu 26.04 LTS con `mdadm RAID 1`, instalación y arranque PXE con FOG Project a través del switch SICSOLINK y el adaptador `2.5 Gbps`, conexión real por Wi-Fi/UDP al dron DJI Tello (`192.168.10.1`) mediante `tello_udp_test.py`, regla de firewall en Windows, ejecución real del script de informes y pruebas de cola en `queue` hacia Gemini API.
- **Perfiles simulados en `tello_agri_system_VF.py` (lista `dispositivos`):** Para demostrar en clase la detección de averías variadas sin romper un equipo real ni comprar sensores o drones agrícolas industriales, los 5 nodos del script cargan escenarios técnicos basados en valores reales de taller y campo (el Nodo 2 de sonda ESP32 es una simulación 100% por software):
  - **Nodo 1 (`192.168.1.211`, Dron Agrícola PoC):** Modela un *DJI Agras T20* con el variador `ESC #2` a `82 °C` (límite `75 °C`) y atasco del `15%` en la `Boquilla #3` (baja de `3.9 L/min` a `3.1 L/min`).
  - **Nodo 2 (`192.168.1.212`, Sonda de Olivar ESP32):** Simula una sonda de suelo con humedad correcta (`24.5%` y `1.4 dS/m`) pero baja señal (`RSSI -65 dBm`) y `8.2%` de pérdida de paquetes MQTT por óxido en el conector `U.FL`.
  - **Nodo 3 (`192.168.1.203`, Portátil Cliente ThinkPad):** Modela un equipo recién desplegado con Windows 11 Pro, CPU a `45 °C`, NVMe al `99%` y batería degradada al `58%` (`33.1 Wh` de `57.0 Wh` tras 410 ciclos).
  - **Nodo 4 (`192.168.1.201`, Estación FOG HP ProDesk):** Modela un volcado Multicast a `2.45 Gbps` en `3m 12s`, disco NVMe al `100%` y 16 GB de RAM correctos.
  - **Nodo 5 (`192.168.1.10`, Servidor Core Producción):** Refleja la configuración de la `VM-1` con `mdadm RAID 1 [UU]`, baja carga (`Load Avg: 0.22`) y latencia de red entre `0.3 ms` y `1.1 ms`.

**Características técnicas del hardware principal utilizado**

| Elemento | Modelo | Especificaciones clave |
| :--- | :--- | :--- |
| **Portátil Host** | Lenovo ThinkPad T14s | AMD Ryzen PRO, 16 GB RAM, SSD NVMe 1 TB, Windows 11 Pro |
| **Switch de Red** | SICSOLINK G6402BF | 4 puertos RJ45 `2.5 Gbps` + 2 puertos SFP+ `10 Gbps` |
| **Adaptador de Red** | AISENS A109-0710 | USB-C 3.2 a Ethernet `2.5 Gbps` (chip Realtek 2.5GbE) |
| **Dron de Pruebas** | Ryze / DJI Tello | Peso 80 g, Wi-Fi `2.4 GHz`, control SDK 2.0 por UDP (`8889`/`8890`) |

**Fragmento de código fuente (procesamiento automático de la cola hacia Gemini)**

Los scripts completos (`tello_agri_system_VF.py`, `tello_udp_test.py` y `procesar_cola_gemini.py`) se adjuntan en la entrega y en el repositorio de GitHub, y los ficheros de configuración (`Netplan`, `dhcpd.conf`, firewall y `Task Scheduler`) se detallan en el bloque 4. Este fragmento muestra la comprobación de red y el procesamiento de `procesar_cola_gemini.py`:

```python
def hay_internet(timeout=3):
    try:
        with socket.create_connection(("generativelanguage.googleapis.com", 443), timeout=timeout):
            return True
    except OSError:
        return False


def procesar_cola():
    pendientes = [f for f in QUEUE_DIR.iterdir() if f.is_file()]
    if not pendientes or not os.environ.get("GEMINI_API_KEY") or not hay_internet():
        return

    client = genai.Client()
    for archivo in pendientes:
        try:
            informe = analizar_registro(client, archivo)
            fecha = time.strftime("%Y%m%d_%H%M%S")
            salida = REPORTS_DIR / f"{archivo.stem}_gemini_{fecha}.md"
            salida.write_text(informe, encoding="utf-8")
            shutil.move(str(archivo), str(PROCESSED_DIR / archivo.name))
        except Exception as err:
            guardar_log(f"Error con {archivo.name}: {err}")
```

## Grado de cumplimiento de las previsiones de orden y tiempo previstas.

El proyecto se terminó dentro de las **40 horas** previstas siguiendo el orden de las 5 fases. En la red física, Netplan y FOG Project tardé unas 3 horas menos de lo calculado porque ya trabajo habitualmente con equipos y redes. Esas 3 horas las dediqué a ajustar las coordenadas de `FPDF` (para que cada informe entrara en una sola hoja A4), afinar el control UDP en `tello_udp_test.py` y preparar la regla de firewall junto con `procesar_cola_gemini.py`.

## Aplicación de criterios de calidad establecidos.

Los controles definidos en la planificación dieron estos resultados:

- El enlace cableado entre el adaptador AISENS y el switch SICSOLINK negoció correctamente a `2.5 Gbps` sin cortes durante el arranque PXE.
- El método `generar_grafico_nodo()` validó el número de series dibujadas antes de insertar las imágenes en cada PDF (`[OK] Gráfico validado (servidor): 4 series en ax1, 4 en ax2`).
- El archivo `CastInnova_Debug.log` quedó limpio de avisos de librerías externas y los 5 CSV se exportaron en `utf-8-sig` para abrirse en Excel con tildes y símbolo `°C`.

## Normas de seguridad aplicadas.

Durante las sesiones de montaje y pruebas seguí cuatro normas fijas:

1. Revisar siempre los cables del switch SICSOLINK antes de encender la `VM-1`, confirmando que no había conexión con la red del instituto.
2. Activar la regla `Tello_Isolate_Outside_Subnet` únicamente después de conectar al Wi-Fi del DJI Tello y desactivarla al acabar.
3. Comprobar antes de cada `git push` que la clave `GEMINI_API_KEY` no aparece en ningún archivo del repositorio.
4. Mantener bloques `try / except / finally` en Python para borrar imágenes temporales al terminar y enviar el comando `land` al dron ante cualquier fallo o parada manual.

\newpage

## Localización y descripción de problemas.

Durante las pruebas reales aparecieron varios fallos que obligaron a ajustar la configuración inicial.

Al principio, los ordenadores conectados al switch devolvían `Server response timeout` al intentar arrancar por PXE porque el tráfico de Hyper-V no salía por la tarjeta correcta o el *Secure Boot* bloqueaba el fichero de arranque.

Cuando probé el código de control con el DJI Tello físico dentro de una habitación, noté que los movimientos programados no eran precisos: a veces el dron avanzaba menos o más de lo pedido y otras veces ignoraba un comando. Al revisar el comportamiento comprobé varias causas juntas: el dron usa **UDP** sin garantía de entrega, la banda de **`2.4 GHz`** está muy saturada en interiores, no tiene GPS y depende del **flujo óptico** de la cámara inferior (que falla con suelos lisos o luz irregular), y además la batería de segunda mano duraba solo unos 6 minutos.

Al aislar el portátil en la subred `192.168.10.0/24` para proteger la prueba del dron, surgieron dos problemas más: primero, si se crea una regla `Block` sobre `0.0.0.0/0` junto con una regla `Allow` en Windows Firewall, la regla `Block` tiene prioridad y corta también la conexión con el dron (y además bloquear `127.0.0.0/8` o `255.255.255.255` afecta a servicios locales y a DHCP); segundo, mientras el portátil está aislado no tiene internet para consultar a Gemini.

Por último, en la parte de informes en Python, `FPDF` lanzó errores `UnicodeEncodeError` al encontrarse caracteres fuera de `latin-1`, las librerías externas llenaban la consola de avisos y había que prever qué hacer si faltaba internet en clase o en el taller.

## Propuesta razonada de soluciones alternativas.

Para resolver el problema de PXE vinculé el conmutador virtual `vSwitch-PXE-Aislado` solo al adaptador USB-C AISENS, desactivé *Secure Boot* en la BIOS de los PCs cliente y configuré FOG para servir `undionly.kpxe` y `ipxe.efi`.

Con el DJI Tello no es posible cambiar de UDP a TCP porque su firmware solo acepta UDP. Para mejorar la respuesta al máximo apliqué dos medidas juntas. A nivel inalámbrico, antes de volar desactivo el Bluetooth del portátil, apago el Wi-Fi de teléfonos cercanos, me alejo de routers y microondas con línea de visión directa, desconecto el cable del adaptador `AISENS 2.5G` y desactivo la reconexión automática a otras redes Wi-Fi. A nivel de código en `tello_udp_test.py`, vacío el buffer del socket antes de cada comando, compruebo que la respuesta venga solo de `192.168.10.1`, espero confirmación `ok` en el puerto `8889` con `timeout` y reintentos limitados, utilizo movimientos cortos (`20` a `40` cm) con pausas y dejo `land` en `finally`. Para las demostraciones agrícolas en clase mantuve además el hilo `_vuelo_simulado`.

En el firewall de Windows corregí el problema de prioridades usando una única regla de bloqueo dirigida solo a los rangos IP externos (`1.0.0.0-126.255.255.255`, `128.0.0.0-192.168.9.255` y `192.168.11.0-255.255.255.254`), respetando `127.0.0.0/8`, `192.168.10.0/24` y el broadcast DHCP `255.255.255.255`. Para analizar los registros sin bajar el firewall durante el vuelo, `tello_udp_test.py` guarda la sesión en `queue` y `procesar_cola_gemini.py` (programado en **Windows Task Scheduler** con `pythonw.exe` y permiso para ejecutarse con batería) envía los archivos a Gemini en cuanto vuelve internet y los mueve a `processed` dejando el resultado en `reports`.

En `tello_agri_system_VF.py`, creé `_limpiar_texto_pdf()` usando `.encode('latin-1', 'replace').decode('latin-1')` para evitar los fallos de `FPDF`, silencié las librerías externas con `logging.basicConfig(level=logging.ERROR)` dejando mi propio `logger_castinnova` (`propagate = False`), y preparé `consultar_gemini_api()` con respaldo automático en el **Motor de Auditoría CastInnova** si no hay internet o falta la clave API.

\newpage

## Descripción de la batería de pruebas que corroboren el buen funcionamiento del sistema.

Para comprobar el sistema completo realicé 7 pruebas diferenciando las pruebas sobre red/hardware físico y las validaciones del motor de informes:

1. **TEST-01 (VM-1 real `192.168.1.10`):** Comprobación del espejo `mdadm RAID 1 (/dev/md0)` en estado `[UU]`, latencia `ping` (`0.3 a 1.1 ms`) y estado activo de `isc-dhcp-server`, `tftpd-hpa` y `nfs-kernel-server`.
2. **TEST-02 (Red física 2.5G y perfil Nodo 4):** Verificación del enlace `2.5 Gbps` en el switch SICSOLINK, arranque PXE en cliente y validación del perfil `Estación de Trabajo FOG` (`192.168.1.201`).
3. **TEST-03 (Perfil Nodo 3, Portátil Cliente):** Ejecución de la regla de desgaste de batería ACPI (`58%`) y temperatura de CPU (`45 °C`) para el nodo `192.168.1.203`.
4. **TEST-04 (Perfil Nodo 1, Dron Agrícola PoC):** Ejecución del hilo `_vuelo_simulado` verificando que salta la alerta por `82 °C` en `ESC #2` y la caída de caudal en `Boquilla #3`.
5. **TEST-05 (Perfil simulado Nodo 2, Sonda de Olivar):** Verificación de lectura de humedad (`24.5%`) y alerta por `8.2%` de pérdida de paquetes MQTT (`-65 dBm`).
6. **TEST-06 (Motor global `tello_agri_system_VF.py`):** Ejecución completa de los 5 nodos verificando el cruce con `INVENTARIO_CASTINNOVA`, las gráficas `ax1/ax2`, los 5 CSV y los 5 PDFs con QR.
7. **TEST-07 (DJI Tello físico, firewall y cola `queue`):** Conexión Wi-Fi a `192.168.10.1` con `Tello_Isolate_Outside_Subnet` activa, ejecución de `tello_udp_test.py` esperando `ok` y guardando el registro en `queue`, y generación automática del informe en `reports` mediante `procesar_cola_gemini.py` tras desactivar la regla y recuperar internet.

| ID Prueba | Elemento probado | Qué se comprobó | Resultado | Estado |
| :--- | :--- | :--- | :--- | :--- |
| **TEST-01** | VM-1 (`192.168.1.10`) | Espejo `RAID 1`, `ping` y servicios FOG | `RAID 1 [UU]`, `0.3 a 1.1 ms`, servicios OK | **OK** |
| **TEST-02** | Red 2.5G / Nodo 4 | Arranque PXE y perfil `192.168.1.201` | Menú PXE operativo; enlace 2.5G estable | **OK** |
| **TEST-03** | Perfil Nodo 3 | Reglas CPU y batería ACPI | CPU `45 °C`; alerta de batería al `58%` | **OK** |
| **TEST-04** | Perfil Nodo 1 | Hilo `_vuelo_simulado` y límites ESC | Alerta en `ESC #2` (`82 °C`) y boquilla | **OK** |
| **TEST-05** | Perfil Nodo 2 | Simulación humedad y pérdida MQTT | Suelo `24.5%`; alerta `8.2% Packet Loss` | **OK** |
| **TEST-06** | Script global (5/5) | Gráficas, stock, CSV y 5 PDFs | `5 CSV` y `5 PDF` creados sin errores | **OK** |
| **TEST-07** | Tello físico + Cola | Firewall, prueba UDP y envío diferido | Aislamiento OK; `queue -> reports` funcional | **OK (con límite óptico interior)** |

\newpage

**Evidencia de ejecución en Visual Studio Code**

En la siguiente captura se ve la ejecución real de `tello_agri_system_VF.py` en **Visual Studio Code**. Arriba aparecen la lectura de `GEMINI_API_KEY` y el diccionario `INVENTARIO_CASTINNOVA`, y en la consola inferior se muestra la auditoría del quinto nodo (`Servidor Core Producción 192.168.1.10`), la validación de las 4 series de gráficas y la creación de los 5 informes PDF:

![Ejecución real del script en la terminal de VS Code](docs_img/capt_cade_python.png)

**Cruce automático con el stock del taller (CADE Jaén)**

Según el diccionario `INVENTARIO_CASTINNOVA` (líneas 79 a 86 en la captura), cada repuesto tiene valor `True` (en almacén) o `False` (pedir a proveedor):

- **Nodo 1 (`Dron Agrícola`):** `Pasta térmica K5 Pro` (`True` -> **EN STOCK - Almacén CADE Jaén**) y `Boquillas TeeJet / Hélices Agras` (`False` -> **SOLICITADO A PROVEEDOR MAYORISTA**).
- **Nodo 2 (`Sonda de Olivar`):** `Módulo ESP32-WROOM-32U (Conector U.FL)` (`False` -> **SOLICITADO A PROVEEDOR MAYORISTA**) y `Antena Direccional 8dBi (Wi-Fi / LoRa)` (`True` -> **EN STOCK**).
- **Nodo 3 (`Portátil Cliente`):** `Batería OEM Lenovo ThinkPad (57Wh)` (`False` -> **SOLICITADO A PROVEEDOR MAYORISTA**).
- **Nodos 4 y 5 (`Estación FOG` y `Servidor Core`):** Sin piezas pendientes (`[]`); el informe indica: *"No se requiere sustitución de componentes físicos. Equipo validado en producción"*.

\newpage

**Muestra visual de los informes técnicos generados**

En esta imagen se ve el resultado final de los informes PDF generados por la plataforma:

![Muestra de los Informes generados](docs_img/Muestra_Informes_Auditoría_Diagnóstico.jpg)

Cada archivo PDF generado (formato `CastInnova_Reporte_X_...pdf`) sale en una sola hoja A4 con cinco zonas: cabecera con datos del taller y número de ticket (`Ref: TKT-2611-N0X-...`), tabla técnica con IP/MAC y lecturas del nodo, gráfica doble `matplotlib` (`150 DPI`), diagnóstico técnico junto al plan de mantenimiento (indicando si procede de `GEMINI 2.5 FLASH` o del `MOTOR DE AUDITORÍA CASTINNOVA`), y bloque inferior con el stock de CADE Jaén y el código QR en formato JSON.

\newpage

# Documentación del sistema

## Introducción.

Esta plataforma es una herramienta práctica pensada para ahorrar tiempo en el mantenimiento de ordenadores y equipos de campo en un taller técnico o en un centro educativo.

En lugar de instalar programas ordenador por ordenador y redactar después el diagnóstico de cada avería uno por uno, el sistema automatiza las dos tareas. Por un lado, permite preparar varios ordenadores a la vez mediante un cable de red propio, sin molestar a la red principal del centro. Por otro lado, revisa el estado de los equipos (como el desgaste de una batería, la temperatura de un motor de dron o la señal de un sensor agrícola) y crea informes claros en PDF con gráficas y con la lista de repuestos disponibles en el almacén.

En los apartados siguientes se explica paso a paso cómo instalar el sistema desde cero, cómo configurarlo y cómo usarlo en el día a día.

## Manual de instalación.

**Paso 1: Activar Hyper-V y crear el conmutador virtual aislado en Windows 11 Pro**

1. Abrir **"Activar o desactivar las características de Windows"**, marcar **Hyper-V** y reiniciar.
2. Conectar el adaptador **USB-C AISENS (2.5 Gbps)** al portátil y unirlo por cable Cat6a al **puerto 1 del switch SICSOLINK**.
3. Abrir **PowerShell como Administrador** y ejecutar (sustituyendo `"Ethernet 2"` por el nombre exacto que muestre `Get-NetAdapter`):

```powershell
# 1. Ver el nombre del adaptador USB-C 2.5G
Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, LinkSpeed

# 2. Crear el conmutador virtual externo aislado (ajustar NetAdapterName si cambia)
New-VMSwitch -Name "vSwitch-PXE-Aislado" `
             -NetAdapterName "Ethernet 2" `
             -AllowManagementOS $true

# 3. Asignar la IP fija 192.168.1.100 en Windows 11
New-NetIPAddress -InterfaceAlias "vEthernet (vSwitch-PXE-Aislado)" `
                 -IPAddress 192.168.1.100 `
                 -PrefixLength 24
```

**Paso 2: Crear la VM-1 y fijar la IP en Ubuntu Server con Netplan**

1. En Hyper-V crear la **VM-1** (Generación 2, mínimo 4 GB de RAM, dos discos virtuales para `RAID 1` y conectada a `vSwitch-PXE-Aislado`). En la pestaña *Seguridad*, desmarcar **Habilitar arranque seguro (Secure Boot)**.
2. Una vez instalado Ubuntu Server 26.04 LTS, configurar **Netplan** para dejar la interfaz `eth0` fija en la red aislada `192.168.1.0/24` (sin puerta de enlace ni DNS externos porque esta red no sale a internet):

```yaml
# Archivo: /etc/netplan/00-installer-config.yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    eth0:
      dhcp4: false
      addresses:
        - 192.168.1.10/24
```

3. Aplicar la configuración:

```bash
sudo netplan apply
```

**Paso 3: Instalar FOG Project dentro de la VM-1**

Para descargar los paquetes de FOG sin conectar el switch físico a la red del instituto, se añade temporalmente en Hyper-V un segundo adaptador de red (`eth1`) conectado al `Default Switch`, se añade `eth1: { dhcp4: true }` en `/etc/netplan/00-installer-config.yaml` y se aplica con `sudo netplan apply`. Al terminar la instalación de FOG se borra ese bloque de Netplan y el adaptador temporal en Hyper-V, dejando solo `eth0`:

```bash
# 1. Actualizar Ubuntu e instalar herramientas basicas
sudo apt update && sudo apt install -y git tar wget

# 2. Clonar el repositorio oficial de FOG Project en /opt
cd /opt
sudo git clone https://github.com/FOGProject/fogproject.git
cd fogproject/bin

# 3. Ejecutar el instalador de FOG
sudo ./installfog.sh
```

Respuestas durante la instalación:

- **Distribución Linux:** `2` (Ubuntu / Debian).
- **Tipo de instalación:** `N` (Normal Server).
- **Interfaz de red:** `eth0` (`192.168.1.10`).
- **¿Usar FOG como servidor DHCP?:** `Y`.
- **Archivo de arranque:** `undionly.kpxe` (con soporte UEFI `ipxe.efi`).

**Paso 4: Instalar librerías de Python y preparar carpetas de trabajo**

En la terminal de PowerShell dentro de la carpeta `Risala_Al_Mansoura`, instalar las dependencias y crear las carpetas de la cola de análisis:

```powershell
# Instalar librerias para PDF, graficas, codigos QR e IA de Google
pip install fpdf matplotlib google-genai "qrcode[pil]" pillow

# Crear carpetas para la cola automatica de Gemini
New-Item -ItemType Directory -Force -Path queue, processed, reports
```

## Manual de configuración/administración.

El mantenimiento diario se divide en cuatro puntos principales.

**1. Rango DHCP (`/etc/dhcp/dhcpd.conf`) y revisión del RAID 1**

En `VM-1` (`192.168.1.10`), el rango DHCP se limita de `.201` a `.210` para respetar las direcciones `.211` y `.212`:

```text
# Extracto de /etc/dhcp/dhcpd.conf en VM-1 (FOG Server)
subnet 192.168.1.0 netmask 255.255.255.0 {
    option subnet-mask 255.255.255.0;
    range dynamic-bootp 192.168.1.201 192.168.1.210;
    default-lease-time 21600;
    max-lease-time 43200;
    next-server 192.168.1.10;
    filename "undionly.kpxe"; # Para clientes UEFI se configura regla condicional con ipxe.efi
}
```

Comandos de revisión en Ubuntu Server:

```bash
# Comprobar discos activos [UU] en RAID 1
sudo mdadm --detail /dev/md0

# Comprobar servicios DHCP, TFTP y NFS
sudo systemctl status isc-dhcp-server tftpd-hpa nfs-kernel-server
```

**2. Protección contra interferencias y aislamiento por Firewall en pruebas del DJI Tello**

Antes de volar el DJI Tello por Wi-Fi (`192.168.10.0/24`), se siguen estos pasos para reducir interferencias en `2.4 GHz` y evitar saltos de red:

1. Desactivar **Bluetooth** en Windows 11 y desconectar el cable del adaptador **AISENS 2.5G** durante la sesión Wi-Fi.
2. En **Configuración > Red e internet > Wi-Fi > Administrar redes conocidas**, dejar **Conectar automáticamente** activo solo en `TELLO-XXXXXX` y quitarlo en las demás redes.
3. Apagar el Wi-Fi o zona Wi-Fi de teléfonos cercanos y mantener línea de visión directa lejos de routers y microondas.
4. Conectar al Wi-Fi `TELLO-XXXXXX` y activar una única regla de firewall en **PowerShell como Administrador** que bloquea direcciones IP externas respetando `127.0.0.0/8`, `192.168.10.0/24` y el broadcast DHCP `255.255.255.255`:

```powershell
# Crear la regla una sola vez
New-NetFirewallRule -DisplayName "Tello_Isolate_Outside_Subnet" `
  -Direction Outbound `
  -Action Block `
  -RemoteAddress @("1.0.0.0-126.255.255.255", "128.0.0.0-192.168.9.255", "192.168.11.0-255.255.255.254") `
  -Enabled False

# Activar despues de conectar al Wi-Fi del DJI Tello
Set-NetFirewallRule -DisplayName "Tello_Isolate_Outside_Subnet" -Enabled True

# Desactivar al terminar para recuperar internet y lanzar la cola de Gemini
Set-NetFirewallRule -DisplayName "Tello_Isolate_Outside_Subnet" -Enabled False
```

**3. Clave de Google Gemini API y tarea programada (Task Scheduler)**

Para usar Gemini 2.5 Flash, se configura la variable de entorno en el sistema (o en la sesión de terminal antes de ejecutar el script):

```powershell
# Sesion actual
$env:GEMINI_API_KEY="tu_clave_aqui"

# Permanente para Task Scheduler
[System.Environment]::SetEnvironmentVariable(
  "GEMINI_API_KEY", "tu_clave_aqui", "User"
)
```

Sin clave o sin internet, `tello_agri_system_VF.py` aplica automáticamente el **Motor Local CastInnova**.

Para programar la revisión automática de la carpeta `queue` cada 2 minutos en segundo plano mediante `procesar_cola_gemini.py` (permitiendo la ejecución también con batería), se ejecuta en PowerShell:

```powershell
$ruta = "C:\Risala_Al_Mansoura"
$accion = New-ScheduledTaskAction -Execute "pythonw.exe" `
  -Argument "procesar_cola_gemini.py" `
  -WorkingDirectory $ruta
$disparador = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
  -RepetitionInterval (New-TimeSpan -Minutes 2)
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
  -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "CastInnova_Cola_Gemini" `
  -Action $accion -Trigger $disparador -Settings$ajustes
```

**4. Actualización del stock del taller (`INVENTARIO_CASTINNOVA`)**

En `tello_agri_system_VF.py` (líneas 79 a 86), se actualiza cada repuesto cambiando entre `True` (disponible) y `False` (pedir a proveedor):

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

**Guía rápida de fallos comunes**

| Problema | Causa habitual | Solución |
| :--- | :--- | :--- |
| El PC cliente no recibe IP PXE | Servicio DHCP parado en VM-1 | `sudo systemctl restart isc-dhcp-server` |
| Error `TFTP Open Timeout` | Puerto UDP 69 bloqueado | `sudo ufw allow 69/udp` y reiniciar `tftpd-hpa` |
| El dron ignora órdenes o se desvía | Interferencia `2.4 GHz` o suelo liso | Apagar Bluetooth/Wi-Fi cercano, esperar `ok` y mejorar luz |
| Sin internet tras probar el dron | Regla de aislamiento activa | Desactivar `Tello_Isolate_Outside_Subnet` en PowerShell (punto 2) |
| Python avisa `Falta 'fpdf'` | Librerías no instaladas | `pip install fpdf matplotlib google-genai "qrcode[pil]" pillow` |
| Sale `[Motor Local]` en consola | Sin Wi-Fi o sin `GEMINI_API_KEY` | Normal; configurar `GEMINI_API_KEY` para usar nube |

## Manual de usuario.

Para utilizar el sistema en el taller basta seguir cuatro pasos:

1. Revisar el switch **SICSOLINK** y comprobar que solo están enchufados el adaptador USB-C del portátil y los ordenadores a clonar (nunca un cable de la red del instituto).
2. Para clonar un equipo por PXE, encender el PC cliente, pulsar `F12` para elegir arranque **LAN / PXE IPv4** y seleccionar la imagen en el menú de **FOG Project**.
3. Abrir la terminal en Visual Studio Code dentro de `Risala_Al_Mansoura` y lanzar el programa de auditoría (o `python tello_udp_test.py` cuando se realice una prueba física con el DJI Tello):

```powershell
python tello_agri_system_VF.py
```

4. Esperar a que aparezca `=== Auditoría Global Finalizada: 5/5 Reportes Empresariales Generados ===` para recoger los **5 PDF** y los **5 CSV** en la carpeta. Si antes se hicieron pruebas del dron en modo aislado, al desactivar la regla de firewall los informes de Gemini aparecerán solos en `reports` al ejecutarse la siguiente vuelta de `Task Scheduler`.

\newpage

# Evaluación del proyecto

## Grado de cumplimiento de los objetivos fijados.

Los objetivos principales del proyecto se han cumplido, dejando documentadas las limitaciones físicas reales que aparecieron en las pruebas de interior con el dron:

- **Red PXE a 2.5 Gbps aislada:** FOG Project operativo sobre Ubuntu Server 26.04 LTS en Hyper-V (`192.168.1.10`) conectado al switch SICSOLINK sin tocar la red del instituto.
- **Motor de auditoría para 5 nodos:** `tello_agri_system_VF.py` evalúa los perfiles Agro-IoT e informáticos, valida las gráficas `ax1/ax2`, cruza el stock de CADE Jaén y genera los 5 CSV y 5 PDF con QR.
- **Gemini API, respaldo local y cola automática:** Consulta segura mediante variable de entorno, motor local de respaldo y procesamiento en `queue` / `processed` / `reports` mediante `tello_udp_test.py` y `procesar_cola_gemini.py`.
- **Pruebas físicas con DJI Tello:** La espera de `ok` por UDP y la regla de firewall mejoraron la estabilidad del enlace, aunque la precisión exacta de movimiento en una habitación sigue limitada por el flujo óptico, la ausencia de GPS y la banda `2.4 GHz`.

| Bloque | Objetivo inicial | Resultado comprobado | Valoración |
| :--- | :--- | :--- | :--- |
| **1. Servidor PXE 2.5G** | Clonar por red sin afectar al DHCP del aula | Switch 2.5G + FOG aislados y operativos | **Cumplido** |
| **2. Dron físico y perfiles IoT** | Probar control UDP y auditar perfiles Agro-IoT | Alertas y perfiles OK; control Tello con límite óptico interior | **Cumplido con límite físico en sala** |
| **3. Nodos IT y Server** | Revisar RAID 1 y perfiles de PC/portátil | `RAID 1 [UU]` verificado y reglas ACPI/CPU OK | **Cumplido** |
| **4. IA, Cola y PDFs** | Generar CSV, PDF con QR y envío tras aislamiento | `5/5 CSV`, `5/5 PDF` y flujo `queue -> reports` probado | **Cumplido** |

## Propuesta de modificaciones o ampliaciones futuras del sistema implementado.

A partir de esta base de red y código Python se pueden añadir cuatro mejoras en el futuro:

1. **Lectura directa en vivo por red (`SSH`, `WMI` y `MQTT`):** Sustituir los perfiles cargados en `dispositivos` por lecturas en tiempo real: entrar por `SSH` a la `VM-1` para leer `mdadm --detail`, leer la batería de portátiles Windows con `psutil/WMI` y comprar una sonda física ESP32 conectada a un broker `Mosquitto MQTT` en Ubuntu.
2. **Revisión básica de vídeo con la cámara del dron (`OpenCV`):** Usar `OpenCV` en Python para analizar fotos de la cámara del dron y detectar zonas secas en un olivar o luces rojas de fallo en un armario de servidores.
3. **Panel web local (Flask o FastAPI):** Aprovechar la `VM-2` reservada (`192.168.1.11`) para montar una web interna donde consultar las gráficas, revisar los archivos de `queue` y descargar los PDFs desde el navegador.
4. **Integración con Odoo:** En mi trabajo diario uso **Odoo** para presupuestos y facturas. Conectar el diccionario de stock con la API de Odoo permitiría crear un borrador de presupuesto automático cada vez que un informe marque una pieza como `SOLICITADO A PROVEEDOR MAYORISTA`.

\newpage

## Valoración personal global del proyecto.

Este proyecto ha sido la práctica más completa que he hecho en **ASIR**, porque me ha permitido juntar lo que hemos visto en clase con mi trabajo diario como técnico autónomo en *CastInnova Informática* y mi título de piloto de drones A1/A3.

Normalmente en el instituto vemos cada asignatura por separado: redes en una práctica, Linux en otra y scripts cortos en otra. Aquí he tenido que hacer que todo funcione junto: sacar FOG desde Hyper-V por un adaptador `2.5 Gbps` sin interferir en la red del centro, comprobar en persona por qué un dron económico controlado por UDP pierde precisión dentro de una habitación, corregir reglas de firewall en Windows y programar una cola en Python para que el análisis con Gemini siga funcionando después de trabajar sin internet.

Comprobar estos problemas reales y buscarles una solución práctica me sirve directamente para mejorar mi trabajo diario manteniendo equipos y redes.

# Bibliografía

Todas las referencias siguen el formato estándar **APA (7.ª edición)**:

- Canonical Ltd. (s.f.). *Ubuntu Server Documentation: Netplan y gestión de RAID con mdadm*. Consultado el 7 de diciembre de 2026, de [https://ubuntu.com/server/docs](https://ubuntu.com/server/docs)
- FOG Project. (s.f.). *FOG Project Documentation: Instalación, administración PXE y clonación Multicast*. Consultado el 7 de diciembre de 2026, de [https://docs.fogproject.org/](https://docs.fogproject.org/)
- Google AI for Developers. (s.f.). *Gemini API Documentation y SDK oficial de Python (google-genai)*. Consultado el 7 de diciembre de 2026, de [https://ai.google.dev/docs](https://ai.google.dev/docs)
- I.E.S. Virgen del Carmen, Departamento de Informática. (2026). *Índice Proyecto Intermodular ASIR y Markdown explicado desde cero (v3)* [Material docente interno].
- Matplotlib Development Team. (s.f.). *Matplotlib Documentation*. Consultado el 7 de diciembre de 2026, de [https://matplotlib.org/stable/index.html](https://matplotlib.org/stable/index.html)
- Microsoft Learn. (s.f.). *Documentación técnica de Windows Server, Hyper-V y PowerShell (NetSecurity y ScheduledTasks)*. Consultado el 7 de diciembre de 2026, de [https://learn.microsoft.com/es-es/](https://learn.microsoft.com/es-es/)
- PyFPDF. (s.f.). *PyFPDF Documentation*. Consultado el 7 de diciembre de 2026, de [https://pyfpdf.readthedocs.io/](https://pyfpdf.readthedocs.io/)
- Python Software Foundation. (s.f.). *Python 3 Standard Library Documentation*. Consultado el 7 de diciembre de 2026, de [https://docs.python.org/3/](https://docs.python.org/3/)
- Ryze Tech / DJI. (2020). *Tello SDK 2.0 User Guide*. Consultado el 7 de diciembre de 2026, de [https://www.ryzerobotics.com/tello/downloads](https://www.ryzerobotics.com/tello/downloads)