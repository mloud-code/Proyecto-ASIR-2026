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
header-includes:
  - \usepackage{xurl}
  - \usepackage{float}
  - \floatplacement{figure}{H}
  - \setlength{\emergencystretch}{3em}
---
\newpage

# Definición y justificación

## Breve descripción del Proyecto.

En este proyecto he montado una plataforma práctica de mantenimiento informático para el trabajo diario de un taller técnico o un aula. El sistema une dos tareas habituales de un técnico de sistemas: instalar sistemas operativos por red con **FOG Project 1.8.0** (arranque PXE) y revisar el estado de los equipos con un script en **Python** (`tello_agri_system_VF.py`) apoyado en la API libre de **Google Gemini**.

Para evitar comprar servidores dedicados, uso mi portátil **Lenovo ThinkPad T14s** con **Hyper-V** y una máquina virtual con **Ubuntu Server 26.04 LTS** (`VM1-CI-SRV-PXE01`, IP `192.168.1.10`) conectada a un switch físico **SICSOLINK** de 2.5 Gbps totalmente separado de la red del instituto. El script evalúa 5 nodos técnicos (equipos informáticos y perfiles simulados de Agro-IoT), consulta Gemini o aplica reglas locales sin internet, revisa el stock de mi taller (*CastInnova Informática*, CADE Jaén) y genera 5 archivos CSV y 5 informes PDF con gráficas y código QR.

Para las pruebas reales por Wi-Fi con el dron físico **DJI Tello** (`192.168.10.0/24`), he añadido aislamiento con el firewall de Windows, un script de pruebas UDP (`tello_udp_test.py`) y una cola automática (`procesar_cola_gemini.py` con **Task Scheduler**) que envía los registros de `queue` a Gemini al recuperar la conexión. Sobre ese mismo esquema de cola he desarrollado además el módulo de demostración real en patio 360° (`tello_patio_demo.py` y `procesar_cola_AI.py`), que captura vídeo `H.264` y 4 fotografías con **OpenCV** (`UDP 11111`), registra duración del vuelo, alturas `ToF`, batería y temperatura antes y después de aterrizar, y genera un informe PDF de auditoría con gráficas, fotos reales y código QR. Todo el código está en GitHub: [https://github.com/mloud-code/Proyecto-ASIR-2026](https://github.com/mloud-code/Proyecto-ASIR-2026)

\newpage

## Finalidad y rendimiento deseado.

El objetivo principal es aplicar en un solo sistema real lo aprendido en **ASIR**: virtualización, redes locales, servicios Linux (DHCP con Kea, TFTP, FTP, NFS y Apache), seguridad con firewall y programación en Python.

Antes de empezar el montaje definí los objetivos principales del laboratorio:

1. Separar por completo mi servidor DHCP de la red del *I.E.S. Virgen del Carmen*, para que ningún equipo del centro reciba direcciones de mi red de pruebas.
2. Superar la velocidad habitual de 100 Mbps o 1 Gbps en despliegues por red usando el adaptador USB-C de 2.5 Gbps, cables Cat6a y el switch SICSOLINK.
3. Evitar que los scripts de Python se detengan si no hay internet en clase o si el portátil está aislado durante pruebas del DJI Tello, combinando reglas locales con la cola en `queue`.
4. Generar los 5 informes PDF y los 5 CSV en menos de 15 segundos, comprobando antes que ninguna gráfica salga vacía (al menos una serie en `ax1` y `ax2`, como `4` y `4` en el Nodo 5).

Para comprobar el rendimiento comparé los mínimos previstos con los resultados obtenidos en las pruebas del laboratorio y en los perfiles del motor de auditoría:

| Parámetro | Mínimo buscado | Resultado obtenido | Forma de comprobación |
| :--- | :--- | :--- | :--- |
| **Latencia de red y servicios Linux** | Menos de 5 ms | Entre 0.3 ms y 1.1 ms | `ping` a `192.168.1.10` y `systemctl status` |
| **Velocidad de red PXE** | 1.0 Gbps | Hasta 2.45 Gbps (enlace 2.5G) | Prueba por cable Cat6a y perfil Nodo 4 |
| **Aviso de calor en dron** | Cortar a 75 °C | Detecta 82 °C en `ESC #2` | Regla de temperatura en el perfil del Nodo 1 |
| **Aviso de batería baja** | Avisar bajo 70% | Detecta batería al 58% | Lectura ACPI (33.1 Wh de 57.0 Wh) en Nodo 3 |
| **Control de gráficas** | 0 gráficas vacías | `>= 1` serie en `ax1` y `ax2` (ej. `4` y `4` en Nodo 5) | Contador automático en `matplotlib` |
| **Tiempo para 5 PDFs** | Menos de 15 segundos | Unos 10 segundos | Consola de VS Code y `CastInnova_Debug.log` |

\newpage

## Servicios que cumplirá el sistema una vez implantado.

Una vez en marcha, la plataforma cubre estas tareas:

- **Asignación de IPs y arranque PXE (Kea DHCP y TFTP):** Ubuntu Server (`192.168.1.10`, VM-1) entrega una IP del rango `192.168.1.201` a `192.168.1.210` mediante `kea-dhcp4-server` a los PCs conectados al switch y envía por TFTP el archivo de arranque (`undionly.kkpxe` en BIOS o `ipxe.efi` en UEFI).
- **Clonación rápida de equipos (FOG Project 1.8.0):** Permite capturar la imagen de un equipo ya configurado y copiarla por red (NFS, FTP y HTTP/HTTPS) a varios ordenadores mediante el enlace de 2.5 Gbps.
- **Auditoría técnica de 5 nodos (IT y Agro-IoT):** El script `tello_agri_system_VF.py` analiza 5 escenarios (dron agrícola, sonda ESP32 de olivar, portátil de cliente, estación FOG y servidor Linux) y detecta fallos de temperatura, pérdida de paquetes o desgaste de batería.
- **Diagnóstico con Gemini API, modo local y cola automática:** Envía los datos por HTTPS al modelo **`gemini-3.5-flash-lite`** (con rotación automática a modelos alternativos si hay saturación). Si no hay internet o el portátil está aislado en la red Wi-Fi del DJI Tello (`192.168.10.0/24`), trabaja el **Motor de Auditoría CastInnova** en local; tanto `tello_udp_test.py` como `tello_patio_demo.py` guardan sus registros JSON en `queue`, y `procesar_cola_gemini.py` o `procesar_cola_AI.py` los procesan al recuperar la conexión generando informes Markdown y PDF con gráficas, fotos reales y código QR.
- **Control de stock e informes PDF con QR:** Revisa `INVENTARIO_CASTINNOVA` para indicar qué piezas hay en el taller (`EN STOCK - Almacén CADE Jaén`) y cuáles pedir (`SOLICITADO A PROVEEDOR MAYORISTA`), e incluye un código QR en cada PDF.

## Evaluación de diversas soluciones alternativas.

Antes de elegir el montaje definitivo, comparé varias alternativas y descarté las que no encajaban por precio, seguridad o recursos de mi portátil.

Como piloto certificado de drones (A1/A3), descarté usar un dron agrícola real como el *DJI Agras T20* y sensores de suelo industriales en el centro porque tienen un coste muy alto y no es seguro ni viable volar drones pesados dentro de un edificio. Compré únicamente un **DJI Tello** de segunda mano (47,50 EUR) para hacer pruebas reales de conexión UDP, telemetría (batería, temperatura y altura `ToF`) y captura de vídeo por cámara, mientras que los datos del dron agrícola y de la sonda de olivar ESP32 se simulan por software en Python sin riesgos ni gasto extra.

Para instalar sistemas operativos, descarté ir ordenador por ordenador con una memoria USB porque lleva demasiado tiempo en talleres y aulas; **FOG Project** automatiza la tarea por red. En virtualización elegí **Microsoft Hyper-V** frente a VirtualBox porque viene incluido en Windows 11 Pro, gasta menos RAM y mantuvo estable el adaptador USB-C de 2.5 Gbps. Por último, descarté ejecutar una IA local pesada como *Ollama* porque mi ThinkPad T14s tiene 16 GB de RAM y ya mueve Windows 11 y la máquina virtual; la **API libre de Gemini** con motor local de respaldo evita sobrecargar el portátil.

| Parte del sistema | Opción descartada | Opción elegida | Motivo |
| :--- | :--- | :--- | :--- |
| **Virtualización** | VirtualBox / VMware | **Microsoft Hyper-V** | Incluido en Windows 11 Pro y estable con USB 2.5G. |
| **Instalación de sistemas** | Memoria USB equipo por equipo | **FOG Project 1.8.0 (Linux)** | Software libre, rápido por red y válido para Windows y Linux. |
| **Pruebas Dron e IoT** | Dron agrícola y sensores físicos | **DJI Tello + Simulación Python** | Seguro y barato en interior; perfiles de campo simulados. |
| **Motor de IA** | IA local pesada (Ollama) | **Gemini API + Motor Local** | No carga la RAM del portátil y funciona también sin internet. |
| **Red de pruebas** | Red del aula (100M / 1G) | **Switch 2.5G Aislado** | Evita conflictos DHCP con el centro y mejora la velocidad. |

## Justificación de la solución elegida.

Me decidí por **Hyper-V + Ubuntu Server con FOG 1.8.0 + Switch SICSOLINK 2.5G + Python con Gemini API** por estas razones:

- **Bajo coste:** Usando mi portátil, software libre y la API libre de Gemini (0,00 EUR), solo he gastado **137,50 EUR** en hardware.
- **Integra los contenidos de ASIR:** Une hardware, redes a 2.5 Gbps, servicios Linux (`kea-dhcp4`, `tftpd-hpa`, `vsftpd`, `apache2`), gestión de volúmenes `LVM`, reglas de firewall en Windows y scripts en Python.
- **Funciona con y sin internet:** Si falta conexión o se activa el firewall para aislar el DJI Tello, el sistema sigue trabajando en local y envía la cola `queue` cuando vuelve internet.
- **Aplicación real en Jaén:** Combinar soporte informático con mantenimiento de drones agrícolas y sensores de olivar encaja con las necesidades de empresas y cooperativas de la provincia.

\newpage

# Planificación

## Estructura general del proyecto.

La infraestructura está organizada en cuatro bloques para separar la red de pruebas de la red del instituto:

![Esquema Técnico de Arquitectura](docs_img/Esquema_Proyecto_Mohamed_Moussa_1.png)

*Nota sobre el esquema:* El diagrama refleja el diseño inicial del laboratorio (`mdadm RAID 1`, `VM-2` planificada y `gemini-2.5-flash`). En el montaje final, `/images` y el sistema van sobre **LVM** (47 GB) con `VM1-CI-SRV-PXE01-Disk2.vhdx` listo para ampliación o `RAID 1`, `VM-2` sigue sin desplegar, el código utiliza directamente `gemini-3.5-flash-lite`, el DJI Tello ronda los 87 g con protectores y se añadieron `tello_patio_demo.py`, `procesar_cola_AI.py` y el puerto de vídeo `UDP 11111` sobre el mismo flujo `queue` y la subred `192.168.10.0/24`.

El primer bloque es el portátil **Lenovo ThinkPad T14s** con Windows 11 Pro e **Hyper-V**. Dentro funciona la máquina virtual **VM-1** (`VM1-CI-SRV-PXE01`, `Ubuntu Server 26.04 LTS`, IP `192.168.1.10`) con **FOG Project 1.8.0**, `kea-dhcp4-server`, `tftpd-hpa`, `vsftpd`, `apache2` y almacenamiento `LVM`. Durante la fase de instalación y validación web desde el host, se mantuvo temporalmente un segundo adaptador (`eth1` sobre `Default Switch`, IP DHCP `172.21.90.63`) para descargar paquetes y acceder al panel `https://172.21.90.63/fog/management/`, quedando `eth0` (`192.168.1.10`) dedicada exclusivamente a `vSwitch-PXE-Aislado` al conectar clientes físicos mediante el adaptador `Realtek USB 2.5GbE`. En el esquema dejé previstas dos direcciones extra de gestión (`192.168.1.11` para una futura `VM-2` de monitorización y `192.168.1.20` como reserva del host), pero en el montaje actual todo el control corre directamente desde Windows 11 usando la interfaz del adaptador USB-C (`192.168.1.100`) para ahorrar RAM.

El segundo bloque es la red física aislada a 2.5 Gbps: el adaptador **AISENS A109-0710** se une mediante cable **UTP Cat6a** al switch **SICSOLINK G6402BF** (4 puertos RJ45 de 2.5G y 2 puertos SFP+ de 10G).

El tercer bloque son los equipos auditados: los ordenadores por cable en el switch (`192.168.1.201` a `.203`) y los dos perfiles Agro-IoT simulados en el plan de red (`192.168.1.211` y `.212`). Aparte, para las pruebas físicas por Wi-Fi con el dron DJI Tello se usa su subred de fábrica (`192.168.10.0/24`, IP del dron `192.168.10.1`).

El cuarto bloque es la conexión HTTPS (puerto `443`) con **Google Gemini API (`gemini-3.5-flash-lite`)** cuando el portátil tiene acceso a internet.

\newpage

**Tabla de direccionamiento IP y MAC (Red `192.168.1.0/24` y pruebas Wi-Fi Tello)**

| Equipo / Nodo | IP | MAC / Interfaz | Estado y función |
| :------------------ | :--------------------- | :--------------------------- | :----------------------------- |
| **Servidor Core (Nodo 5)** | `192.168.1.10` | `90:1B:0E:5B:31:A1` | Activo en VM-1: FOG 1.8.0, Kea DHCP, TFTP, FTP, Apache y LVM (47 GB) |
| **VM-2 Gestión (Planificada)** | `192.168.1.11` | Hyper-V vSwitch | Reservada en el esquema para futura ampliación |
| **Reserva Gestión Host** | `192.168.1.20` | Interfaz Gestión | Reservada en el plan IPAM |
| **Host Windows (AISENS USB-C)** | `192.168.1.100` | USB-C 3.2 a 2.5GbE | Activo: enlace físico al switch, VS Code y Python |
| **Estación FOG (Nodo 4)** | `192.168.1.201` | `00:1A:2B:3C:4D:5E` | PC cliente PXE y perfil auditado en Python |
| **Cliente PC 2 (Aula)** | `192.168.1.202` | Cable Cat6 (Puerto 2) | Segundo PC para probar arranque PXE |
| **Portátil Cliente (Nodo 3)** | `192.168.1.203` | `F8:E4:3B:2A:1C:7D` | Perfil portátil ThinkPad (batería ACPI y CPU) |
| **Dron Agrícola (Nodo 1)** | `192.168.1.211` | `60:60:1F:A3:B2:C1` | Perfil simulado dron agrícola (bomba y calor ESC) |
| **Sonda Olivar (Nodo 2)** | `192.168.1.212` | `A4:CF:12:8B:7C:6D` | Perfil simulado sonda ESP32 (humedad y MQTT) |
| **DJI Tello (Prueba física)** | `192.168.10.1` | Red Wi-Fi `TELLO-632079` | Pruebas reales UDP (órdenes, telemetría y vídeo H.264) en `192.168.10.0/24` |

Reservar `.10` a `.100` para infraestructura, `.201` a `.210` para DHCP dinámico y desde `.211` para nodos IoT evita conflictos de direcciones IP.

\newpage

**Tabla de puertos de red**

| Proto | Puerto | Origen | Destino | Uso |
| :---------- | :--------- | :------------------- | :------------------- | :--------------------------------- |
| **UDP** | `67/68` | PCs Cliente | `192.168.1.10` | `kea-dhcp4-server` (IP en arranque PXE) |
| **UDP** | `69` | PCs Cliente | `192.168.1.10` | `tftpd-hpa` (`undionly.kkpxe` / `ipxe.efi`) |
| **TCP** | `21` | FOG / Clientes | `192.168.1.10` | `vsftpd` (gestión de imágenes FOG) |
| **TCP/UDP** | `2049` | PCs Cliente | `192.168.1.10` | `nfs-kernel-server` (volcado de imagen) |
| **TCP** | `80/443` | Navegador | `192.168.1.10` | Panel HTTPS y arranque HTTP (`apache2`) |
| **UDP** | `8889` | PC (Python) | `192.168.10.1` | Envío de órdenes SDK al DJI Tello |
| **UDP** | `8890` | `192.168.10.1` | PC (Python) | Recepción de telemetría y estado Tello |
| **UDP** | `11111` | `192.168.10.1` | PC (Python) | Vídeo H.264 con OpenCV (`tello_patio_demo.py`) |
| **TCP** | `1883` | Sonda ESP32 | Gestión / Broker | Lecturas por MQTT (perfil simulado) |
| **TCP** | `443` | PC (Python) | Google Gemini | Consulta HTTPS a `gemini-3.5-flash-lite` |

\newpage

## Documentación técnica necesaria.

Durante el desarrollo consulté la siguiente documentación:

- El esquema de red y la tabla IPAM para mantener las mismas direcciones IP y MAC en Ubuntu Server y en Python.
- La documentación de Ubuntu Server 26.04 LTS y FOG Project 1.8.0 para configurar **Netplan**, la ampliación de volúmenes **`LVM`** (`lvextend` y `resize2fs`) y el servidor DHCP **`kea-dhcp4-server`** (`/etc/kea/kea-dhcp4.conf` para BIOS y UEFI).
- El manual **Tello SDK 2.0** (puertos UDP `8889`, `8890` y `11111`), además de referencias técnicas de sondas agrícolas ESP32, variadores `ESC` y baterías ACPI para construir perfiles de simulación realistas.
- Las guías de librerías de Python (`google-genai`, `matplotlib`, `fpdf2`, `qrcode`, `pillow` y `opencv-python`) y comandos PowerShell de Windows Firewall, Hyper-V y Task Scheduler.

## Fases de ejecución.

Organicé las **40 horas** de trabajo en **5 fases** seguidas, revisando cada fase antes de empezar la siguiente:

1. **Fase 1 (6 horas):** Plan de IPs, activación de Hyper-V en Windows 11 Pro, conexión del adaptador AISENS al switch SICSOLINK con cables Cat6a y creación del conmutador virtual aislado.
2. **Fase 2 (10 horas):** Instalación de Ubuntu Server 26.04 LTS en `VM1-CI-SRV-PXE01`, con IP `192.168.1.10`, ampliación del volumen `LVM` a 47 GB, configuración de Netplan, despliegue de **FOG Project 1.8.0** (resolviendo el límite de memoria dinámica en Hyper-V) y verificación de servicios PXE.
3. **Fase 3 (6 horas):** Pruebas físicas con el DJI Tello, medidas frente a interferencias en 2.4 GHz, creación de la regla de firewall en Windows para `192.168.10.0/24` y definición de los 5 perfiles de auditoría.
4. **Fase 4 (12 horas):** Programación de `tello_agri_system_VF.py` (Gemini API, motor local, stock, gráficas y PDF/QR), `tello_udp_test.py`, `procesar_cola_gemini.py` con Task Scheduler, y los scripts de demostración 360° con cámara (`tello_patio_demo.py` y `procesar_cola_AI.py`) sobre la misma cola `queue`, `processed` y `reports`.
5. **Fase 5 (6 horas):** Batería de pruebas completa, verificación de los CSV y PDFs, subida a GitHub y redacción de esta memoria en Markdown exportada con Pandoc.

\newpage

| Fase | Tareas principales | Horas | Resultado |
| :--- | :--- | :--- | :--- |
| **Fase 1: Red y Hyper-V** | Tabla IPAM, switch 2.5G y `vSwitch` en USB-C | 6 h | Red física `192.168.1.0/24` aislada |
| **Fase 2: Servidor PXE** | VM-1 Ubuntu, Netplan, `LVM` (47 GB) y FOG 1.8.0 | 10 h | Servidor PXE y panel HTTPS operativos |
| **Fase 3: Dron y Firewall** | Pruebas físicas Tello UDP y regla `192.168.10.0/24` | 6 h | Pruebas físicas documentadas y 5 perfiles definidos |
| **Fase 4: Python, IA y Cola** | Auditoría 5 nodos, demo 360° con vídeo y cola IA | 12 h | Informes PDF/QR y cola resiliente funcionando |
| **Fase 5: Pruebas y Memoria** | Test final, capturas, GitHub y PDF de memoria | 6 h | 5 reportes PDF + informe 360° validados y memoria terminada |
| **TOTAL PROYECTO** | **Trabajo completo** | **40 h** | **Plataforma probada y documentada** |

\newpage

## Recursos a utilizar, con presupuesto detallado.

Desglose de gastos del proyecto:

### Humanos.

- **Técnico Superior Administrador de Sistemas (ASIR) y Piloto de Drones certificado por AESA/EASA (Categoría Abierta A1/A3, ID: `ESP-RP-000000159964`):** 40 horas de trabajo técnico (redes, servidores, programación en Python y pruebas), calculadas a una tarifa de taller de **25,00 EUR/hora**.
- **Subtotal Recursos Humanos:** **1.000,00 EUR**

### Hardware.

He usado mi portátil de trabajo como host y solo he comprado el material de red 2.5 Gbps y el dron de segunda mano para pruebas físicas:

- **Dron DJI Tello (Segunda mano para pruebas):** **47,50 EUR**
- **Portátil Host Lenovo ThinkPad T14s (AMD Ryzen 5 PRO 6650U, 16 GB RAM, 1 TB NVMe):** **0,00 EUR** *(Equipo propio).*
- **Switch Multi-Gigabit SICSOLINK G6402BF (4 puertos 2.5G RJ45 + 2 SFP+ 10G):** **45,00 EUR**
- **Adaptador AISENS A109-0710 (USB-C 3.2 a 2.5 Gbps) y cables UTP Cat6a:** **45,00 EUR**
- **Subtotal Hardware:** **137,50 EUR**

### Software.

Todos los programas y sistemas utilizados vienen con el portátil o son herramientas libres y gratuitas:

- **Sistema Operativo Host (Windows 11 Pro con Hyper-V):** **0,00 EUR** *(Licencia OEM del portátil).*
- **Sistema Operativo Servidor (Ubuntu Server 26.04 LTS):** **0,00 EUR** *(Software libre GPL).*
- **Plataforma de Clonación PXE (FOG Project 1.8.0):** **0,00 EUR** *(Software libre Open Source).*
- **Herramientas de Desarrollo (Python 3, VS Code, Git, Pandoc, MiKTeX):** **0,00 EUR** *(Gratuitas).*
- **Motor de Inteligencia Artificial (Google Gemini API `gemini-3.5-flash-lite`):** **0,00 EUR** *(API libre de Google).*
- **Subtotal Software:** **0,00 EUR**

\newpage

| Partida | Detalle | Cantidad | Coste Total (EUR) |
| :--- | :--- | :--- | :--- |
| **1. Recursos Humanos** | Técnico ASIR / Piloto A1/A3 (`ESP-RP-000000159964`) | 40 horas (25 EUR/h) | 1.000,00 EUR |
| **2. Hardware PoC Dron** | Dron DJI Tello (segunda mano) | 1 unidad | 47,50 EUR |
| **3. Hardware de Red 2.5G** | Switch SICSOLINK 2.5G + Adaptador AISENS + Cat6a | 1 lote | 90,00 EUR |
| **4. Equipos de Cómputo** | Portátil Lenovo ThinkPad T14s y PCs de pruebas | Propios | 0,00 EUR |
| **5. Software y Gemini API** | Hyper-V, Ubuntu, FOG 1.8.0, Python, FPDF y API libre | Licencias y API libre | 0,00 EUR |
| **COSTE TOTAL PROYECTO** | **Coste total del proyecto** | **-** | **1.137,50 EUR** |

En un taller, instalar y revisar manualmente 15 equipos suele llevar unas 15 horas. Con la red PXE a 2.5 Gbps y la creación automática de informes en Python el tiempo baja a menos de una hora, por lo que el coste de **1.137,50 EUR** se recupera rápido trabajando con varios equipos.

\newpage

## Criterios de calidad y seguridad.

Durante todo el trabajo he aplicado medidas concretas de calidad de código, seguridad de red y seguridad física:

- **Calidad y control de errores en Python:** `tello_agri_system_VF.py` comprueba al principio si están instaladas las librerías (`fpdf`, `matplotlib`, `qrcode`, `google-genai`) y muestra qué comando `pip install` falta si hay error. También fija `logging.basicConfig(level=logging.ERROR)` para que `CastInnova_Debug.log` no se llene de avisos de otras librerías y limpia caracteres inválidos (`/\?%*:|"<>()`) antes de guardar cada PDF. En `procesar_cola_AI.py`, las llamadas a Gemini usan límite de tiempo por hilo, rotación de modelos ante errores transitorios y modo de contingencia local sin borrar el archivo pendiente de `queue`.
- **Seguridad en redes y gestión de claves:** La red PXE funciona aislada en el switch físico SICSOLINK. El panel web de FOG 1.8.0 opera sobre HTTPS con certificado propio, y las credenciales iniciales (`fog` / `password`) deben cambiarse tras el primer acceso. En las pruebas Wi-Fi del DJI Tello se activa una regla de firewall en Windows que bloquea tráfico saliente externo fuera de `192.168.10.0/24` (respetando loopback y broadcast DHCP) y se desactiva la reconexión automática a otras redes Wi-Fi. La clave `GEMINI_API_KEY` nunca se escribe en el código fuente ni se sube a GitHub; se lee desde variables de entorno o desde un archivo `.env` local excluido del repositorio.
- **Seguridad física y almacenamiento:** El DJI Tello vuela siempre con protectores de hélices y envío automático de `land` y `streamoff` en el bloque `finally` ante cualquier fallo o parada con `Ctrl + C`. Además, `tello_patio_demo.py` bloquea el despegue por seguridad si la batería está por debajo del 25% o si la temperatura inicial alcanza los 70 °C (emitiendo aviso preventivo desde 60 °C). En el servidor FOG, el volumen raíz `LVM` (47 GB) ofrece margen suficiente para imágenes y cuenta con un segundo disco virtual (`Disk2`) conectado en Hyper-V para copias o futuro espejo `RAID 1`; en los perfiles simulados, el script avisa cuando un variador `ESC` supera 75 °C.

| Riesgo | Nivel | Medida aplicada |
| :--- | :--- | :--- |
| **Conflicto DHCP con la red del aula** | Muy Alto | Switch físico separado y `vSwitch` unido solo al USB-C. |
| **Interferencias 2.4 GHz o cambio de Wi-Fi** | Alto | Apagar Bluetooth/Wi-Fi cercano, quitar auto-conexión y bloquear salidas fuera de `192.168.10.0/24`. |
| **Subir la clave API a GitHub por error** | Alto | Leer `GEMINI_API_KEY` desde variable de entorno o `.env` local excluido de GitHub. |
| **Acceso no autorizado al panel FOG** | Medio | Panel en red aislada sobre HTTPS y cambio obligatorio de la contraseña por defecto (`fog` / `password`). |
| **Sin internet durante pruebas o aislamiento** | Medio | Motor Local de respaldo y cola automática en `queue` al volver internet. |
| **Gráfica vacía en un PDF** | Medio | Comprobación automática de que `ax1` y `ax2` tengan datos (`>= 1` serie por eje). |
| **Falta de espacio o fallo de disco en FOG** | Medio | Ampliación `LVM` a 47 GB y segundo disco virtual (`Disk2`) preparado en Hyper-V. |

## Normativa aplicable.

El proyecto tiene en cuenta las siguientes leyes y estándares técnicos vigentes en España y la Unión Europea:

- **Normativa de Drones AESA / EASA (Reglamento de Ejecución UE 2019/947 y Real Decreto 517/2024):** Tengo el certificado oficial de piloto a distancia en categoría abierta (**A1/A3**) emitido por AESA con ID **`ESP-RP-000000159964`** (válido hasta el 04/09/2031, CSV: `AESASGEEPGEE0000M25G97VCCG8KDA`). Esta licencia cubre solo la categoría abierta; volar un dron pesado de pulverización agrícola (*DJI Agras T20*) entra en categoría específica y exige permisos y formación extra. Además, el Real Decreto 517/2024 y el Reglamento UE 2019/945 dejan fuera los vuelos en interiores cerrados. Por normativa, seguridad y precio, uso el DJI Tello (80 g, unos 87 g con protectores) para pruebas controladas y simulo la parte agrícola en Python.
- **Protección de Datos (RGPD UE 2016/679 y Ley Orgánica 3/2018, LOPDGDD):** El sistema no guarda nombres, DNI ni datos personales, y las capturas fotográficas de prueba tomadas con el DJI Tello en el patio se realizan sin personas en el encuadre (solo entorno físico de prueba para verificar el enlace de vídeo). Además, esas fotos permanecen en disco local y no se envían a la nube: los archivos CSV, JSON y las consultas a Gemini contienen únicamente datos técnicos de máquinas (IPs de laboratorio, direcciones MAC, temperaturas, batería, alturas `ToF` y estado del hardware).
- **Estándar técnico de cableado (IEEE 802.3bz - 2.5GBASE-T):** Las conexiones entre el adaptador AISENS, el switch SICSOLINK y los equipos cliente siguen este estándar usando cables **UTP Cat6 y Cat6a** para mantener los 2.5 Gbps.

\newpage

# Ejecución/Simulación

## Elaboración de la documentación técnica.

El trabajo técnico se divide en tres partes: el servidor PXE en Hyper-V, las pruebas reales con el DJI Tello y su cola de análisis (`tello_udp_test.py`, `procesar_cola_gemini.py`, `tello_patio_demo.py` y `procesar_cola_AI.py`), y el motor de auditoría de 5 nodos (`tello_agri_system_VF.py`).

**1. Red en Hyper-V y Servidor Core (`VM1-CI-SRV-PXE01`)**

En mi portátil Lenovo ThinkPad T14s (Windows 11 Pro) creé el conmutador virtual externo `vSwitch-PXE-Aislado` unido únicamente al adaptador `Realtek USB 2.5GbE` (AISENS). Sobre él instalé la máquina virtual `VM1-CI-SRV-PXE01` (**Ubuntu Server 26.04.1 LTS**, 6 vCPU, 4096 MB de RAM mínima con memoria dinámica, IP fija `192.168.1.10`) con:

- Almacenamiento sobre **`LVM`** (`/dev/mapper/ubuntu--vg-ubuntu--lv`) ampliado en caliente de 23,47 GiB a 46,95 GiB (47G totales, 38G disponibles) mediante `lvextend` y `resize2fs`, más un segundo disco virtual (`VM1-CI-SRV-PXE01-Disk2.vhdx`) conectado en Hyper-V para futura ampliación o `RAID 1`.
- Servicios de **FOG Project 1.8.0**: `kea-dhcp4-server` (`/etc/kea/kea-dhcp4.conf`, rango `.201` a `.210`), `tftpd-hpa` (arranque por red en puerto `69`), `vsftpd` (transferencia de imágenes), `apache2` (panel web HTTPS en puerto `443` y arranque HTTP en puerto `80`) y `nfs-kernel-server`.

**2. Pruebas reales con DJI Tello, aislamiento de red y cola de informes (`tello_udp_test.py`, `procesar_cola_gemini.py`, `tello_patio_demo.py` y `procesar_cola_AI.py`)**

Cuando pruebo el DJI Tello, conecto el portátil a su Wi-Fi (`192.168.10.0/24`) y activo la regla de firewall en Windows para bloquear cualquier tráfico saliente externo. Como el equipo queda sin internet mientras dura el vuelo, organicé el flujo en tres carpetas (`queue`, `processed` y `reports`):

1. **Prueba básica UDP y cola automática (`tello_udp_test.py` y `procesar_cola_gemini.py`):** Durante la prueba inicial sin internet, `tello_udp_test.py` envía las órdenes UDP al dron (`192.168.10.1:8889`), espera confirmación `ok` y guarda el registro de la sesión en `queue`. Al desactivar el firewall y recuperar internet, una tarea programada en **Windows Task Scheduler** ejecuta cada 2 minutos `procesar_cola_gemini.py` en segundo plano con `pythonw.exe`, envía el registro a `gemini-3.5-flash-lite`, guarda el informe Markdown en `reports` y mueve el original a `processed`.
2. **Demostración real en patio 360° con cámara (`tello_patio_demo.py`):** Para la demostración práctica final añadí un script que ejecuta un vuelo controlado completo sobre entorno virtual Python (`.venv-cv`): entra en modo SDK (`command`), valida antes de despegar batería mínima (`>= 25%`) y temperatura máxima (`< 70 °C`) con respaldo en telemetría `UDP 8890`, activa el vídeo `H.264` (`streamon` por `UDP 11111` leído con **OpenCV**), despega (`takeoff`), asciende `+80 cm` (`up 80`), realiza 4 giros horarios de 90° (`cw 90`) capturando 4 fotografías reales (`cara_1_0deg.jpg` a `cara_4_270deg.jpg`) y la altura `ToF` de cada cara, aterriza (`land`), mide la duración real del vuelo junto con la batería y la temperatura tras aterrizar, cierra el vídeo (`streamoff`) y guarda el JSON estructurado en `queue`.
3. **Procesador resiliente con informe PDF empresarial (`procesar_cola_AI.py`):** Lee los JSON de `queue`, comprueba conectividad al puerto `443`, rota automáticamente entre modelos Gemini (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite` y `gemini-3.8-flash`) con límite de tiempo y reintentos, y si falla la red genera un informe de contingencia local dejando el JSON intacto en `queue` para reprocesarlo después. Cada sesión genera un archivo `.md` y un informe PDF A4 de una sola página con tabla técnica `5x2`, gráfica de 3 paneles (*Alturas ToF 360°*, *Batería Inicial vs Aterrizaje* y *Temperatura Máx. Inicial vs Aterrizaje*), dictamen técnico y acciones preventivas redactadas en español sin inventar métricas no expuestas por el SDK (como `ESC`, corriente o sensor `VPS` inferior), tira con las 4 fotografías reales, huella `SHA-256` y código QR multilínea legible sin conexión (con respaldo `Code 39`). Incluye además las opciones `--offline`, `--solo-pdf` y `--listar-modelos`.

Desde diciembre de 2026, Google redirige las peticiones de `gemini-2.5-flash` en AI Studio hacia `gemini-3.5-flash-lite`.

\newpage

**3. Funcionamiento interno de `tello_agri_system_VF.py`**

La lógica de generación de informes está dentro de la clase **`CastInnovaDiagnostics`**. Para cada uno de los 5 perfiles cargados en la lista `dispositivos`, sigue este recorrido:

1. **Ticket:** genera el identificador (`TKT-AAMM-N0X-...`) y limpia nombres de fichero.
2. **Telemetría:** lanza el hilo `_vuelo_simulado` si el nodo es dron.
3. **Motor híbrido:** consulta Gemini si hay `GEMINI_API_KEY` y red; si no, usa el motor local.
4. **Stock:** cruza el resultado con `INVENTARIO_CASTINNOVA`.
5. **Gráficas:** genera `ax1` y `ax2` con Matplotlib y comprueba que ambos ejes contengan datos.
6. **Exportación:** guarda el CSV y el PDF en A4 con código QR.

**Separación entre pruebas reales en hardware y perfiles simulados en Python**

Para distinguir claramente qué se probó en equipos físicos y qué parte usa datos simulados dentro de `tello_agri_system_VF.py`:

- **Pruebas reales en hardware:** Montaje de Hyper-V, servidor Ubuntu 26.04 LTS (`VM1-CI-SRV-PXE01`) con ampliación `LVM` a 47 GB, instalación completa de **FOG Project 1.8.0** con `kea-dhcp4-server`, `tftpd-hpa`, `vsftpd` y `apache2` (panel HTTPS operativo), enlace físico a través del switch SICSOLINK y el adaptador 2.5 Gbps, pruebas reales por Wi-Fi/UDP con el dron DJI Tello (`192.168.10.1`) tanto con `tello_udp_test.py` como en vuelo 360° con cámara `UDP 11111` (`tello_patio_demo.py`, 4 fotos reales, lecturas `ToF`, duración, batería y temperatura al aterrizar), regla de firewall en Windows, y procesamiento real de la cola `queue` hacia Gemini API (`procesar_cola_gemini.py` y `procesar_cola_AI.py`).
- **Perfiles simulados en `tello_agri_system_VF.py` (lista `dispositivos`):** Para demostrar en clase la detección de averías variadas sin romper un equipo real ni comprar sensores o drones agrícolas industriales, los 5 nodos del script cargan escenarios técnicos basados en valores reales de taller y campo (el Nodo 2 de sonda ESP32 es una simulación 100% por software):
  - **Nodo 1 (`192.168.1.211`, Dron Agrícola PoC):** Modela un *DJI Agras T20* con el variador `ESC #2` a 82 °C (límite 75 °C) y atasco del 15% en la `Boquilla #3` (baja de 3.9 L/min a 3.1 L/min).
  - **Nodo 2 (`192.168.1.212`, Sonda de Olivar ESP32):** Simula una sonda de suelo con humedad correcta (24.5% y 1.4 dS/m) pero baja señal (`RSSI -65 dBm`) y 8.2% de pérdida de paquetes MQTT por óxido en el conector `U.FL`.
  - **Nodo 3 (`192.168.1.203`, Portátil Cliente ThinkPad):** Modela un equipo recién desplegado con Windows 11 Pro, CPU a 45 °C, NVMe al 99% y batería degradada al 58% (33.1 Wh de 57.0 Wh tras 410 ciclos).
  - **Nodo 4 (`192.168.1.201`, Estación FOG HP ProDesk 600 G6):** Modela un volcado Multicast a 2.45 Gbps en 3m 12s, disco NVMe al 100% y 16 GB de RAM correctos.
  - **Nodo 5 (`192.168.1.10`, Servidor Core Producción):** Modela la monitorización del servidor principal (`VM1-CI-SRV-PXE01`) con carga baja (`Load Avg: 0.21-0.25`) y latencia de red entre 0.3 ms y 1.1 ms.

\newpage

**Características técnicas del hardware principal utilizado**

| Elemento | Modelo | Especificaciones clave |
| :--- | :--- | :--- |
| **Portátil Host** | Lenovo ThinkPad T14s | AMD Ryzen 5 PRO 6650U, 16 GB RAM, SSD NVMe 1 TB, Windows 11 Pro |
| **Switch de Red** | SICSOLINK G6402BF | 4 puertos RJ45 2.5 Gbps + 2 puertos SFP+ 10 Gbps |
| **Adaptador de Red** | AISENS A109-0710 | USB-C 3.2 a Ethernet 2.5 Gbps (chip Realtek 2.5GbE) |
| **Dron de Pruebas** | Ryze / DJI Tello | Peso 80 g (87 g con protectores), Wi-Fi 2.4 GHz, SDK 2.0 por UDP (8889/8890) y vídeo H.264 (11111) |

**Fragmento de código fuente (procesamiento automático de la cola hacia Gemini)**

Los 5 scripts (`tello_udp_test.py`, `tello_patio_demo.py`, `procesar_cola_AI.py`, `tello_agri_system_VF.py` y `procesar_cola_gemini.py`) se adjuntan en la entrega y en el repositorio de GitHub, y los ficheros de configuración (`Netplan`, `kea-dhcp4.conf`, firewall y `Task Scheduler`) se detallan en el bloque 4. Este fragmento muestra la lógica base de comprobación de red y cola en `procesar_cola_gemini.py` (ampliada después en `procesar_cola_AI.py` con rotación de modelos, contingencia local y generación PDF/QR):

```python
def hay_internet(timeout=3):
    try:
        with socket.create_connection((GEMINI_HOST, GEMINI_PORT), timeout=timeout):
            return True
    except OSError:
        return False

def procesar_cola():
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    pendientes = sorted(
        [f for f in QUEUE_DIR.iterdir() if f.is_file() and not f.name.startswith(".")],
        key=lambda p: p.stat().st_mtime,
    )
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not pendientes or not api_key or not hay_internet():
        return

    client = genai.Client(api_key=api_key)
    for archivo in pendientes:
        try:
            informe = analizar_registro(client, archivo)
            sello = datetime.now().strftime("%Y%m%d_%H%M%S")
            salida = REPORTS_DIR / f"{archivo.stem}_gemini_{sello}.md"
            salida.write_text(informe + "\n", encoding="utf-8")
            shutil.move(str(archivo), str(PROCESSED_DIR / archivo.name))
        except Exception as err:
            guardar_log(f"Error con {archivo.name}: {err}")
```

## Grado de cumplimiento de las previsiones de orden y tiempo previstas.

El proyecto se terminó dentro de las **40 horas** previstas siguiendo el orden de las 5 fases. En la red física y Netplan tardé unas 3 horas menos de lo calculado porque ya trabajo habitualmente con equipos y redes. Esas 3 horas las dediqué a resolver el fallo de memoria `OOM` en Hyper-V durante el despliegue de FOG 1.8.0, ajustar las coordenadas de `FPDF` (para que cada informe entrara en una sola hoja A4), afinar el control UDP y la captura `OpenCV` en `tello_udp_test.py` y `tello_patio_demo.py`, y preparar la regla de firewall junto con la cola de informes (`procesar_cola_gemini.py` y `procesar_cola_AI.py`).

\newpage

## Aplicación de criterios de calidad establecidos.

Los controles definidos en la planificación dieron estos resultados:

- El enlace cableado entre el adaptador AISENS y el switch SICSOLINK negoció correctamente a 2.5 Gbps sin cortes durante las pruebas.
- El servidor **FOG Project 1.8.0** quedó validado con `apache2`, `kea-dhcp4`, `tftpd-hpa` y `vsftpd` activos (`active (running)`), con 33.95 GiB libres en el nodo de almacenamiento.
- El método `generar_grafico_nodo()` validó el número de series dibujadas antes de insertar las imágenes en cada PDF (`[OK] Gráfico validado (servidor): 4 series en ax1, 4 en ax2`).
- El archivo `CastInnova_Debug.log` quedó limpio de avisos de librerías externas y los 5 CSV se exportaron en `utf-8-sig` para abrirse en Excel con tildes y símbolo `°C`.
- En `tello_patio_demo.py` y `procesar_cola_AI.py` se validaron en vuelo real la verificación de las 4 fotografías en disco (`4/4`), las medidas post-vuelo (duración, batería y temperatura al aterrizar), la maquetación en una sola página A4 sin solapes y la lectura del código QR multilínea desde un teléfono móvil.

## Normas de seguridad aplicadas.

Durante las pruebas mantuve estas medidas de seguridad:

1. Revisar siempre los cables del switch SICSOLINK antes de encender la `VM-1`, confirmando que no había conexión con la red del instituto.
2. Mantener el panel web de FOG Project 1.8.0 sobre HTTPS y cambiar la contraseña inicial por defecto (`fog` / `password`) tras el primer inicio de sesión.
3. Activar la regla `Tello_Isolate_Outside_Subnet` únicamente después de conectar al Wi-Fi del DJI Tello y desactivarla al acabar.
4. Comprobar antes de cada `git push` que ni la clave `GEMINI_API_KEY` ni el archivo `.env` local aparecen en el repositorio.
5. Mantener bloques `try / except / finally` en Python para borrar archivos temporales y enviar `land` y `streamoff` ante cualquier fallo o parada manual, además de bloquear el despegue en `tello_patio_demo.py` con batería `< 25%` o temperatura `>= 70 °C`.

\newpage

## Localización y descripción de problemas.

Durante las pruebas reales aparecieron varios fallos que obligaron a ajustar la configuración inicial.

En el despliegue del servidor **FOG Project 1.8.0** sobre Ubuntu Server 26.04 LTS en Hyper-V surgieron dos incidencias críticas: primero, el instalador de Ubuntu asignó solo 23,47 GiB al volumen lógico raíz (`LVM`), espacio insuficiente para almacenar imágenes de sistemas operativos; segundo, al ejecutar `git clone` o `sudo apt install -y unzip`, los procesos morían repentinamente con el mensaje `Killed` (`signal 9`). Al revisar el registro del kernel (`sudo dmesg -T | grep -iE "killed process|out of memory"`), comprobé que el **OOM Killer** de Linux estaba matando procesos críticos (`systemd-network`, `sshd-session`, `rsyslogd`, `systemd-resolve`) porque Hyper-V tenía configurada la memoria dinámica con un mínimo de 512 MB.

Además, al principio los ordenadores conectados al switch devolvían `Server response timeout` al intentar arrancar por PXE porque el tráfico de Hyper-V no salía por la tarjeta correcta o el *Secure Boot* bloqueaba el fichero de arranque.

Cuando probé el código de control con el DJI Tello físico dentro de una habitación, noté que los movimientos programados no eran precisos: a veces el dron avanzaba menos o más de lo pedido y otras veces ignoraba un comando. Al revisar el comportamiento comprobé varias causas juntas: el dron usa **UDP** sin garantía de entrega, la banda de **2.4 GHz** está muy saturada en interiores, no tiene GPS y depende del **flujo óptico** de la cámara inferior (que falla con suelos lisos o luz irregular), y además la batería de segunda mano duraba solo unos 6 minutos.

Al aislar el portátil en la subred `192.168.10.0/24` para proteger la prueba del dron, aparecieron otros dos fallos: al principio, si se crea una regla `Block` sobre `0.0.0.0/0` junto con una regla `Allow` en Windows Firewall, la regla `Block` tiene prioridad y corta también la conexión con el dron (y además bloquear `127.0.0.0/8` o `255.255.255.255` afecta a servicios locales y a DHCP); segundo, mientras el portátil está aislado no tiene internet para consultar a Gemini.

Por último, en los scripts de vídeo e informes en Python aparecieron varios detalles prácticos: `FPDF` lanzó errores `UnicodeEncodeError` con caracteres fuera de `latin-1`; al recibir vídeo `H.264` del Tello por `UDP 11111` con `OpenCV`, FFmpeg llenaba la consola de mensajes de error `[h264 @ ...]` a nivel de C y en ocasiones llegaban paquetes binarios mezclados en `UDP 8889`; además, las peticiones a Gemini podían sufrir saturación temporal (`503`/`429`) y el SDK oficial del Tello no expone datos de `ESC`, corriente ni sensor `VPS` inferior, por lo que había que impedir que el modelo de IA inventara esos valores.

## Propuesta razonada de soluciones alternativas.

Para resolver las incidencias del servidor FOG apliqué tres medidas técnicas: amplié el volumen lógico raíz en caliente al 100% del espacio disponible (`lvextend -l +100%FREE` y `resize2fs`) hasta alcanzar 47 GB; subí la **RAM mínima** de `VM1-CI-SRV-PXE01` en Hyper-V a **4096 MB** (manteniendo 6 procesadores virtuales y *Secure Boot* deshabilitado); y, para evitar el pico de memoria de `git clone`, descargué el paquete `ZIP` oficial de **FOG 1.8.0** con `curl`, lo descomprimí usando el módulo integrado de Python (`python3 -m zipfile`) y asigné permisos de ejecución a `installfog.sh` antes de lanzarlo en modo `standard` (panel HTTPS y netboot HTTP con `kea-dhcp4-server`).

Para resolver el problema de PXE vinculé el conmutador virtual `vSwitch-PXE-Aislado` solo al adaptador USB-C AISENS, desactivé *Secure Boot* en la BIOS de los PCs cliente y configuré FOG para servir `undionly.kkpxe` y `ipxe.efi`.

Con el DJI Tello no es posible cambiar de UDP a TCP porque su firmware solo acepta UDP. Para mejorar la respuesta al máximo hice dos cambios: en la parte inalámbrica, antes de volar desactivo el Bluetooth del portátil, apago el Wi-Fi de teléfonos cercanos, me alejo de routers y microondas con línea de visión directa, desconecto el cable del adaptador `AISENS 2.5G` y desactivo la reconexión automática a otras redes Wi-Fi.

En el código de `tello_udp_test.py`, vacío el buffer del socket antes de cada comando, compruebo que la respuesta venga solo de `192.168.10.1`, espero confirmación `ok` en el puerto `8889` con `timeout` y reintentos limitados, utilizo movimientos cortos (20 a 40 cm) con pausas y dejo `land` en `finally`. Para las demostraciones agrícolas en clase mantuve además el hilo `_vuelo_simulado`.

En el firewall de Windows corregí el problema de prioridades usando una única regla de bloqueo dirigida solo a los rangos IP externos (`1.0.0.0-126.255.255.255`, `128.0.0.0-192.168.9.255` y `192.168.11.0-255.255.255.254`), respetando `127.0.0.0/8`, `192.168.10.0/24` y el broadcast DHCP `255.255.255.255`. Para analizar los registros sin bajar el firewall durante el vuelo, `tello_udp_test.py` guarda la sesión en `queue` y `procesar_cola_gemini.py` (programado en **Windows Task Scheduler** con `pythonw.exe` y permiso para ejecutarse con batería) envía los archivos a Gemini en cuanto vuelve internet y los mueve a `processed` dejando el resultado en `reports`.

En `tello_agri_system_VF.py`, creé `_limpiar_texto_pdf()` usando `.encode('latin-1', 'replace').decode('latin-1')` para evitar los fallos de `FPDF`, silencié las librerías externas con `logging.basicConfig(level=logging.ERROR)` dejando mi propio `logger_castinnova` (`propagate = False`), y preparé `consultar_gemini_api()` con respaldo automático en el **Motor de Auditoría CastInnova** si no hay internet o falta la clave API.

Para el flujo real de patio 360° (`tello_patio_demo.py` y `procesar_cola_AI.py`), añadí un silenciador temporal del descriptor `stderr` (`SilenciadorStderrC`) para limpiar la salida de FFmpeg sin ocultar errores de Python, filtrado de paquetes binarios en `UDP 8889`, respaldo de batería y temperatura mediante la trama `UDP 8890` tanto antes del despegue como tras aterrizar, y lectura del vídeo en un hilo independiente (`CapturadorVideoPatio`). En `procesar_cola_AI.py` incorporé un hilo con `timeout`, rotación automática entre modelos Gemini, reglas estrictas en el prompt (manteniendo la veracidad de los límites del SDK y redactando el dictamen en español técnico), gráficas de 3 paneles con etiquetas protegidas sobre los umbrales de seguridad y un código QR multilínea legible sin internet.

\newpage

## Descripción de la batería de pruebas que corroboren el buen funcionamiento del sistema.

Para comprobar el sistema completo realicé 8 pruebas diferenciando las pruebas sobre red/hardware físico y las validaciones del motor de informes:

1. **TEST-01 (VM-1 real `VM1-CI-SRV-PXE01` / `192.168.1.10`):** Comprobación de la ampliación `LVM` a 47G, acceso al panel web HTTPS de **FOG Project 1.8.0**, latencia `ping` (0.3 a 1.1 ms) y estado activo (`active (running)`) de `kea-dhcp4`, `tftpd-hpa`, `vsftpd` y `apache2` (puertos `80` y `443`).
2. **TEST-02 (Red física 2.5G y perfil Nodo 4):** Verificación del enlace 2.5 Gbps en el switch SICSOLINK, arranque PXE en cliente y validación del perfil `Estación de Trabajo FOG` (`192.168.1.201`).
3. **TEST-03 (Perfil Nodo 3, Portátil Cliente):** Ejecución de la regla de desgaste de batería ACPI (58%) y temperatura de CPU (45 °C) para el nodo `192.168.1.203`.
4. **TEST-04 (Perfil Nodo 1, Dron Agrícola PoC):** Ejecución del hilo `_vuelo_simulado` verificando que salta la alerta por 82 °C en `ESC #2` y la caída de caudal en `Boquilla #3`.
5. **TEST-05 (Perfil simulado Nodo 2, Sonda de Olivar):** Verificación de lectura de humedad (24.5%) y alerta por 8.2% de pérdida de paquetes MQTT (`-65 dBm`).
6. **TEST-06 (Motor global `tello_agri_system_VF.py`):** Ejecución completa de los 5 nodos verificando el cruce con `INVENTARIO_CASTINNOVA`, las gráficas `ax1/ax2`, los 5 CSV y los 5 PDFs con QR.
7. **TEST-07 (DJI Tello físico, firewall y cola `queue`):** Conexión Wi-Fi a `192.168.10.1` con `Tello_Isolate_Outside_Subnet` activa, ejecución de `tello_udp_test.py` esperando `ok` y guardando el registro en `queue`, y generación automática del informe en `reports` mediante `procesar_cola_gemini.py` tras desactivar la regla y recuperar internet.
8. **TEST-08 (Demo real patio 360° con cámara y auditoría PDF IA):** Vuelo completo con `tello_patio_demo.py` sobre `TELLO-632079` (`192.168.10.1`) y procesamiento posterior con `procesar_cola_AI.py` sobre la sesión `tello_patio_20261223_081122.json` (`Ref: TKT-2612-T01-122`), verificando duración de vuelo (`24 s`), consumo real de batería (`58% -> 43%`, `-15%`), evolución térmica (`52~55 °C -> 62~63 °C`, `+8 °C`), alturas `ToF` en las 4 caras (`159, 157, 163, 158 cm`; media `159.2 cm`), `975` fotogramas por `UDP 11111`, `4/4` fotografías guardadas en disco, generación del PDF A4 con 3 gráficas y miniaturas, y lectura del código QR multilínea desde móvil.

| ID Prueba | Elemento probado | Qué se comprobó | Resultado | Estado |
| :--- | :--- | :--- | :--- | :--- |
| **TEST-01** | VM-1 (`192.168.1.10`) | Volumen `LVM`, panel FOG 1.8.0 y servicios | `47G LVM`, panel HTTPS OK, `kea-dhcp4`/`tftpd-hpa`/`vsftpd` activos | **OK** |
| **TEST-02** | Red 2.5G / Nodo 4 | Arranque PXE y perfil `192.168.1.201` | Menú PXE operativo; enlace 2.5G estable | **OK** |
| **TEST-03** | Perfil Nodo 3 | Reglas CPU y batería ACPI | CPU 45 °C; alerta de batería al 58% | **OK** |
| **TEST-04** | Perfil Nodo 1 | Hilo `_vuelo_simulado` y límites ESC | Alerta en `ESC #2` (82 °C) y boquilla | **OK** |
| **TEST-05** | Perfil Nodo 2 | Simulación humedad y pérdida MQTT | Suelo 24.5%; alerta `8.2% Packet Loss` | **OK** |
| **TEST-06** | Script global (5/5) | Gráficas, stock, CSV y 5 PDFs | `5 CSV` y `5 PDF` creados sin errores | **OK** |
| **TEST-07** | Tello físico + Cola | Firewall, prueba UDP y envío diferido | Aislamiento OK; `queue -> reports` funcional | **OK (con límite óptico interior)** |
| **TEST-08** | Demo 360° + PDF IA | Vídeo `UDP 11111`, telemetría post-vuelo y PDF/QR | `24 s`, `58%->43%`, `52~55->62~63 °C`, `4/4` fotos, PDF y QR OK | **OK** |

\newpage

**Evidencia del servidor PXE y despliegue de FOG Project 1.8.0 (TEST-01 y TEST-02)**

En las siguientes cuatro capturas se verifica el funcionamiento real del servidor `VM1-CI-SRV-PXE01` (el resto de capturas del proceso paso a paso y resolución del error `OOM` se recogen en el **Anexo I**):

1. Ampliación en caliente del volumen lógico `ubuntu-vg/ubuntu-lv` hasta 47G (38G libres) para almacenar imágenes PXE:

![Ampliación del almacenamiento LVM a 47G en VM1-CI-SRV-PXE01](docs_img/fog_02_lvm.png)

\newpage

2. Panel web de administración de **FOG Project 1.8.0** operativo sobre HTTPS, mostrando la carga del servidor (`0.21, 0.30, 0.25`) y el nodo de almacenamiento (`Free: 33.95 GiB` / `Used: 9.95 GiB`):

![Panel web Dashboard de FOG Project 1.8.0 operativo](docs_img/fog_08_dashboard.png)

\newpage

3. Verificación en consola de los servicios de arranque por red activos (`kea-dhcp4` usando `/etc/kea/kea-dhcp4.conf`, `tftpd-hpa.service` en el puerto `69` y `vsftpd.service`):

![Servicios kea-dhcp4, tftpd-hpa y vsftpd activos en Ubuntu Server](docs_img/fog_09_servicios.png)

\newpage

4. Arranque PXE real de un cliente (`VM2-PXE-Client`) conectado a `vSwitch-PXE-Aislado`, recibiendo IP por DHCP desde `VM1-CI-SRV-PXE01` y cargando el menú iPXE de **FOG Project 1.8.0** (`TEST-02`):

![Arranque PXE real de un cliente cargando el menú de FOG Project 1.8.0](docs_img/fog_10_pxe_boot.png)

\newpage

**Evidencia de ejecución en Visual Studio Code**

En la siguiente captura se ve la ejecución real de `tello_agri_system_VF.py` en **Visual Studio Code**. Arriba aparecen la lectura de `GEMINI_API_KEY` y el diccionario `INVENTARIO_CASTINNOVA`, y en la consola inferior se muestra la auditoría del quinto nodo (`Servidor Core Producción 192.168.1.10`), la validación de las 4 series de gráficas y la creación de los 5 informes PDF:

![Ejecución real del script en la terminal de VS Code](docs_img/capt_cade_python.png)

En esta ejecución el script trabaja sin clave API usando el motor local de respaldo; los informes de la figura siguiente corresponden a una ejecución posterior conectada a Gemini Cloud.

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

Cada archivo PDF generado (formato `CastInnova_Reporte_X_...pdf`) sale en una sola hoja A4 con cinco zonas: cabecera con datos del taller y número de ticket (`Ref: TKT-AAMM-N0X-...`), tabla técnica con IP/MAC y lecturas del nodo, gráfica doble `matplotlib` (150 DPI), diagnóstico técnico junto al plan de mantenimiento (indicando si procede de `GEMINI 3.5 FLASH-LITE` o del `MOTOR DE AUDITORÍA CASTINNOVA`), y bloque inferior con el stock de CADE Jaén y el código QR en formato JSON.

\newpage

**Evidencia de aislamiento por Firewall y cola automática (TEST-07)**

En la siguiente captura se verifica la regla `Tello_Isolate_Outside_Subnet` (con los tres rangos externos bloqueados), la tarea programada `CastInnova_Cola_Gemini` en estado `Ready` y las carpetas `queue`, `processed` y `reports`:

![Regla de firewall Tello_Isolate_Outside_Subnet, tarea programada y carpetas de cola](docs_img/tello_firewall_cola.png)

La captura muestra las carpetas de trabajo en la carpeta base del laboratorio (`Risala_Al_Mansoura`) tras finalizar las pruebas, dejando `queue` y `processed` limpios antes de preparar la entrega final.

\newpage

**Evidencia de vuelo real 360° con cámara y auditoría PDF IA (TEST-08)**

En la sesión real `tello_patio_20261223_081122.json` (`Ref: TKT-2612-T01-122`, `SHA-256: 2F4539C550595DAF`), `tello_patio_demo.py` completó el vuelo en patio sin incidencias y `procesar_cola_AI.py` generó el informe PDF A4 junto con su versión Markdown:

- **Enlace y duración:** Red `TELLO-632079` (`192.168.10.1`), secuencia completa en `24 s` (`Fallos: Ninguno`).
- **Energía y temperatura:** Batería `58% -> 43%` (`-15%`); temperatura `52~55 °C -> 62~63 °C` (`+8 °C`, `Elevada`).
- **Altimetría `ToF` y vídeo `UDP 11111`:** Media `159.2 cm` (`159, 157, 163, 158 cm`), `975` fotogramas `OpenCV` y `4/4` fotos en disco.
- **IA y trazabilidad:** Validado con `gemini-3.5-flash-lite` y respaldo `gemini-3.1-flash-lite`, con QR multilínea verificado en móvil.

![Informe técnico de auditoría real en vuelo patio 360° y verificación móvil del QR (TEST-08)](docs_img/tello_patio_360_informe_test08.png){ height=13.2cm }

\newpage

# Documentación del sistema

## Introducción.

Esta plataforma es una herramienta práctica pensada para ahorrar tiempo en el mantenimiento de ordenadores y equipos de campo en un taller técnico o en un centro educativo.

En lugar de instalar programas ordenador por ordenador y redactar después el diagnóstico de cada avería uno por uno, el sistema automatiza las dos tareas. Con un cableado propio evita tocar la red del centro para clonar equipos y, al mismo tiempo, revisa el estado de cada nodo (como el desgaste de una batería, la temperatura de un motor de dron o la señal de un sensor agrícola) para sacar informes PDF con gráficas y stock.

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

\newpage

**Paso 2: Crear la VM-1, ampliar LVM y fijar la IP en Ubuntu Server con Netplan**

1. En Hyper-V (host `CI-HST-HV01`) crear la máquina virtual **`VM1-CI-SRV-PXE01`** con las siguientes especificaciones finales (en la pestaña *Seguridad*, desmarcar **Habilitar arranque seguro / Secure Boot**):

| Parámetro Hyper-V | Configuración aplicada en `VM1-CI-SRV-PXE01` |
| :--- | :--- |
| **Generación y Firmware** | Generación 2 (UEFI 64 bits), *Secure Boot* deshabilitado |
| **Procesador y Memoria** | 6 vCPU; RAM dinámica con **mínimo 4096 MB** (evita errores `OOM`) |
| **Almacenamiento (SCSI)** | Disco 1 `VM1-CI-SRV-PXE01.vhdx` (50 GB dinámico, `LVM`) + Disco 2 `Disk2.vhdx` preparado |
| **Adaptadores de red** | `eth0` en `vSwitch-PXE-Aislado` (`192.168.1.10`); `eth1` temporal en `Default Switch` |

2. Una vez instalado Ubuntu Server 26.04 LTS, ampliar el volumen lógico raíz para aprovechar todo el espacio del disco virtual:

```bash
sudo lvextend -l +100%FREE /dev/ubuntu-vg/ubuntu-lv
sudo resize2fs /dev/ubuntu-vg/ubuntu-lv
df -h /
```

3. Configurar **Netplan** para dejar la interfaz `eth0` fija en la red aislada `192.168.1.0/24` (sin puerta de enlace ni DNS externos porque esta red no sale a internet):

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

4. Aplicar la configuración:

```bash
sudo netplan apply
```

**Paso 3: Instalar FOG Project 1.8.0 dentro de la VM-1**

Para descargar los paquetes de FOG sin conectar el switch físico a la red del instituto, se añade temporalmente en Hyper-V un segundo adaptador de red (`eth1`) conectado al `Default Switch`, se añade `eth1: { dhcp4: true }` en `/etc/netplan/00-installer-config.yaml` y se aplica con `sudo netplan apply`. Al terminar la instalación y las pruebas web desde el host, se retira ese adaptador temporal dejando solo `eth0`:

```bash
# 1. Descargar el paquete ZIP oficial de FOG Project 1.8.0 y descomprimir con Python
curl -L -o ~/fog.zip https://github.com/FOGProject/fogproject/archive/refs/heads/master.zip
python3 -m zipfile -e ~/fog.zip ~/
mv ~/fogproject-master ~/fogproject

# 2. Dar permisos de ejecucion y lanzar el instalador
cd ~/fogproject/bin
chmod +x installfog.sh
sudo ./installfog.sh
```

En este montaje descargué `master.zip` (versión 1.8.0); para repetir siempre la misma compilación conviene usar el paquete correspondiente de releases.

Respuestas durante la instalación:

- **Distribución Linux:** `2` (Ubuntu / Debian).
- **Tipo de instalación:** `N` (Normal Server).
- **Interfaz de red:** `eth0` (`192.168.1.10`).
- **¿Usar FOG como servidor DHCP?:** `Y` (configura automáticamente `kea-dhcp4-server`).
- **Modo HTTPS / Netboot / Secure Boot:** `1` (`standard`: panel web por HTTPS y arranque PXE por HTTP).

**Paso 4: Instalar librerías de Python y preparar carpetas de trabajo**

En la terminal de PowerShell dentro de la carpeta `Risala_Al_Mansoura`, instalar las dependencias y crear las carpetas de la cola de análisis:

```powershell
# Crear y activar entorno virtual dedicado (recomendado para OpenCV y dependencias)
python -m venv .venv-cv
.\.venv-cv\Scripts\Activate.ps1

# Instalar librerias para PDF, graficas, video OpenCV, codigos QR e IA de Google
pip install fpdf2 matplotlib google-genai "qrcode[pil]" pillow opencv-python

# Crear carpetas para la cola automatica de Gemini
New-Item -ItemType Directory -Force -Path queue, processed, reports
```

\newpage
## Manual de configuración/administración.

El mantenimiento diario abarca los siguientes apartados.

**1. Configuración de Kea DHCP (`/etc/kea/kea-dhcp4.conf`), seguridad web y revisión de servicios**

En `VM1-CI-SRV-PXE01` (`192.168.1.10`), FOG 1.8.0 gestiona el direccionamiento mediante **Kea DHCP** (`/etc/kea/kea-dhcp4.conf`). El siguiente extracto simplificado muestra solo el rango dinámico (de `.201` a `.210`, dejando libres `.211` y `.212`). El instalador de FOG añade además `client-classes` para entregar el archivo adecuado según BIOS o UEFI: `undionly.kkpxe` (BIOS), `i386-efi/snponly.efi` (UEFI 32 bits), `secureboot/snponly-shimx64.efi` (UEFI 64 bits firmado) o `secureboot/arm64-efi/snponly-shimaa64.efi` (ARM64):

```json
{
  "Dhcp4": {
    "interfaces-config": { "interfaces": [ "eth0" ] },
    "valid-lifetime": 21600,
    "subnet4": [
      {
        "id": 1,
        "subnet": "192.168.1.0/24",
        "pools": [ { "pool": "192.168.1.201 - 192.168.1.210" } ],
        "next-server": "192.168.1.10",
        "boot-file-name": "undionly.kkpxe"
      }
    ]
  }
}
```

Tras el primer acceso a `https://192.168.1.10/fog/management`, es obligatorio cambiar la contraseña inicial del usuario `fog` (`password`) desde *User Management*.

Comandos diarios de revisión en Ubuntu Server:

```bash
# Comprobar espacio libre en el volumen LVM
df -h /

# Comprobar servicios DHCP (Kea), TFTP, FTP y Apache
sudo systemctl status kea-dhcp4-server tftpd-hpa vsftpd apache2 --no-pager

# Validar sintaxis de Kea DHCP (en Debian/Ubuntu usar _kea por AppArmor)
sudo -u _kea kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
```
En Ubuntu el nombre real del servicio para `systemctl enable` es `isc-kea-dhcp4-server`, y `kea-dhcp4-server` actúa como alias.

**2. Protección contra interferencias y aislamiento por Firewall en pruebas del DJI Tello**

Antes de volar el DJI Tello por Wi-Fi (`192.168.10.0/24`), se siguen estos pasos para reducir interferencias en 2.4 GHz y evitar saltos de red:

1. Desactivar **Bluetooth** en Windows 11 y desconectar el cable del adaptador **AISENS 2.5G** durante la sesión Wi-Fi.
2. En **Configuración > Red e internet > Wi-Fi > Administrar redes conocidas**, dejar **Conectar automáticamente** solo en `TELLO-XXXXXX` (aquí `TELLO-632079`) y quitarlo en el resto.
3. Apagar el Wi-Fi o zona Wi-Fi de teléfonos cercanos y mantener línea de visión directa lejos de routers y microondas.
4. Conectar al Wi-Fi del dron (`TELLO-632079`) y activar una única regla de firewall en **PowerShell como Administrador** que bloquea direcciones IP externas respetando `127.0.0.0/8`, `192.168.10.0/24` y el broadcast DHCP `255.255.255.255`:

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
Esta regla aplica únicamente a tráfico IPv4.

**3. Clave de Google Gemini API y tarea programada (Task Scheduler)**

Para usar Gemini 3.5 Flash-Lite, se configura la variable de entorno en el sistema (o en la sesión de terminal antes de ejecutar el script):

```powershell
# Sesion actual
$env:GEMINI_API_KEY="tu_clave_aqui"

# Permanente para Task Scheduler
[System.Environment]::SetEnvironmentVariable(
  "GEMINI_API_KEY", "tu_clave_aqui", "User"
)
```

Sin clave o sin internet, `tello_agri_system_VF.py` aplica automáticamente el **Motor Local CastInnova**, y `procesar_cola_AI.py` (que además lee un archivo `.env` local si existe) genera un informe de contingencia local dejando el JSON en `queue` hasta recuperar conexión.

Para programar la revisión automática de `queue` cada 2 minutos con `procesar_cola_gemini.py` en segundo plano (o con `scripts\procesar_cola_AI.py` usando `$ruta\.venv-cv\Scripts\pythonw.exe` en `-Execute` para generar PDF/QR con el entorno virtual, incluso con batería), se ejecuta en PowerShell:

```powershell
$ruta = (Get-Location).Path
$accion = New-ScheduledTaskAction -Execute "pythonw.exe" `
  -Argument "scripts\procesar_cola_gemini.py" -WorkingDirectory $ruta
$disparador = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
  -RepetitionInterval (New-TimeSpan -Minutes 2)
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
  -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "CastInnova_Cola_Gemini" `
  -Action $accion -Trigger $disparador -Settings $ajustes
```

**4. Actualización del stock del taller (`INVENTARIO_CASTINNOVA`)**

En `tello_agri_system_VF.py` (diccionario al inicio del script), se actualiza cada repuesto cambiando entre `True` (disponible) y `False` (pedir a proveedor):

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
| :------------------- | :------------------ | :------------------------------------- |
| El PC cliente no recibe IP PXE | Servicio Kea DHCP parado en VM-1 | `sudo systemctl restart kea-dhcp4-server` |
| Error `TFTP Open Timeout` | TFTP parado o UDP 69 bloqueado | Revisar firewall y ejecutar `sudo systemctl restart tftpd-hpa` |
| Procesos `Killed` en VM-1 | RAM mínima en Hyper-V (512 MB) | Subir RAM mínima a 4096 MB en Hyper-V |
| El dron ignora órdenes o se desvía | Interferencia 2.4 GHz o suelo liso | Apagar Bluetooth/Wi-Fi cercano, esperar `ok` y mejorar luz |
| Sin internet tras probar el dron | Regla de aislamiento activa | Desactivar `Tello_Isolate_Outside_Subnet` (punto 2) |
| Python avisa `Falta 'fpdf'` u `OpenCV` | `.venv-cv` inactivo o librerías ausentes | Activar `.venv-cv` y reinstalar dependencias (Paso 4) |
| `tello_patio_demo.py` no despega | Batería `< 25%` o temp. `>= 70 °C` | Cargar batería (`>= 60%` recomendado) o dejar enfriar el dron |
| Sale `[Motor Local]` o `[FALLBACK]` en consola | Sin Wi-Fi, sin `GEMINI_API_KEY` o API saturada | Normal; al recuperar internet reprocesar `queue` (o usar `--offline` / `--solo-pdf`) |

## Manual de usuario.

El uso habitual del sistema en el taller sigue este orden:

1. Revisar el switch **SICSOLINK** y comprobar que solo están enchufados el adaptador USB-C del portátil y los ordenadores a clonar (nunca un cable de la red del instituto).
2. Para clonar un equipo por PXE, encender el PC cliente, pulsar `F12` para elegir arranque **LAN / PXE IPv4** y seleccionar la imagen en el menú de **FOG Project**.
3. Abrir la terminal en Visual Studio Code dentro de la carpeta del proyecto con el entorno `.venv-cv` activo y lanzar el flujo deseado:

```powershell
# Auditoria de los 5 nodos (IT y Agro-IoT)
python scripts\tello_agri_system_VF.py

# Demo real 360 grados con el DJI Tello (conectado al Wi-Fi del dron)
python scripts\tello_patio_demo.py

# Procesar la cola de sesiones Tello al recuperar internet (MD + PDF con graficas, fotos y QR)
python scripts\procesar_cola_AI.py
```

4. En la auditoría de 5 nodos, esperar a que aparezca `=== Auditoría Global Finalizada: 5/5 Reportes Empresariales Generados ===` para recoger los **5 PDF** y los **5 CSV** en `reports`. En las pruebas reales del DJI Tello (`tello_udp_test.py` o `tello_patio_demo.py`), al desactivar la regla de firewall y volver a internet, `procesar_cola_AI.py` (o la tarea programada de `Task Scheduler`) genera el informe en `reports` y mueve el JSON procesado a `processed`.

\newpage

# Evaluación del proyecto

## Grado de cumplimiento de los objetivos fijados.

Los objetivos principales del proyecto se han cumplido, dejando documentadas las limitaciones físicas reales que aparecieron en las pruebas de interior con el dron y la resolución de incidencias del servidor:

- **Red PXE a 2.5 Gbps aislada:** **FOG Project 1.8.0** operativo sobre Ubuntu Server 26.04 LTS en Hyper-V (`192.168.1.10`) con volumen `LVM` ampliado a 47 GB y servicios `kea-dhcp4`, `tftpd-hpa`, `vsftpd` y `apache2` activos sin tocar la red del instituto.
- **Motor de auditoría para 5 nodos:** `tello_agri_system_VF.py` evalúa los perfiles Agro-IoT e informáticos, valida las gráficas `ax1/ax2`, cruza el stock de CADE Jaén y genera los 5 CSV y 5 PDF con QR.
- **Gemini API, respaldo local y cola automática:** Consulta segura mediante variable de entorno o `.env` local, rotación entre modelos Gemini, motor local de respaldo y procesamiento en `queue` / `processed` / `reports` mediante `procesar_cola_gemini.py` y `procesar_cola_AI.py`.
- **Pruebas físicas con DJI Tello y demo 360°:** La espera de `ok` por UDP, los controles previos de batería y temperatura y la regla de firewall mejoraron la estabilidad del enlace; además, `tello_patio_demo.py` validó en patio la captura real de vídeo y 4 fotos (`UDP 11111`, `OpenCV`) junto con duración, alturas `ToF`, batería y temperatura al aterrizar, aunque la precisión en interiores sigue limitada por el flujo óptico, la ausencia de GPS y la banda 2.4 GHz.

| Bloque | Objetivo inicial | Resultado comprobado | Valoración |
| :--- | :--- | :--- | :--- |
| **1. Servidor PXE 2.5G** | Clonar por red sin afectar al DHCP del aula | Switch 2.5G + FOG 1.8.0 (`kea-dhcp4`) aislados y operativos | **Cumplido** |
| **2. Dron físico, cámara y perfiles IoT** | Probar control UDP, vídeo real y perfiles Agro-IoT | Vuelo 360° + 4 fotos `OpenCV` + telemetría OK; límite óptico interior | **Cumplido con límite físico en sala** |
| **3. Nodos IT y Server** | Validar almacenamiento y perfiles de PC/portátil | `LVM 47G` + panel HTTPS verificados y reglas ACPI/CPU OK | **Cumplido** |
| **4. IA, Cola y PDFs** | Generar CSV, PDF con QR y envío tras aislamiento | `5/5 CSV/PDF` + informe PDF/QR 360° y flujo `queue -> reports` probado | **Cumplido** |

## Propuesta de modificaciones o ampliaciones futuras del sistema implementado.

Como evolución del proyecto quedan planteadas las siguientes ampliaciones:

1. **Tolerancia a fallos con `mdadm RAID 1` sobre el segundo disco virtual:** Aprovechar el segundo disco ya conectado en Hyper-V (`VM1-CI-SRV-PXE01-Disk2.vhdx`) para configurar una matriz espejo `mdadm RAID 1` dedicada al directorio `/images` de FOG Project.
2. **Lectura directa en vivo por red (`SSH`, `WMI` y `MQTT`):** Sustituir los perfiles cargados en `dispositivos` por lecturas en tiempo real: entrar por `SSH` a la `VM-1` para leer `df -h` y el estado de `kea-dhcp4-server`, leer la batería de portátiles Windows con `psutil/WMI` y comprar una sonda física ESP32 conectada a un broker `Mosquitto MQTT` en Ubuntu.
3. **Análisis automático sobre la captura de vídeo `OpenCV` ya implementada:** Actualmente `tello_patio_demo.py` ya recibe el vídeo `H.264` por `UDP 11111` con `OpenCV` y guarda 4 fotografías reales en el informe PDF; el siguiente paso sería aplicar algoritmos de visión artificial sobre esas capturas para detectar zonas secas en un olivar o luces rojas de fallo en un armario de servidores.
4. **Panel web local (Flask o FastAPI):** Aprovechar la `VM-2` reservada (`192.168.1.11`) para montar una web interna donde consultar las gráficas, revisar los archivos de `queue` y descargar los PDFs desde el navegador.
5. **Integración con Odoo:** En mi trabajo diario uso **Odoo** para presupuestos y facturas. Conectar el diccionario de stock con la API de Odoo permitiría crear un borrador de presupuesto automático cada vez que un informe marque una pieza como `SOLICITADO A PROVEEDOR MAYORISTA`.

## Valoración personal global del proyecto.

Este proyecto ha sido la práctica más completa que he hecho en **ASIR**, porque me ha permitido juntar lo que hemos visto en clase con mi trabajo diario como técnico autónomo en *CastInnova Informática* y mi título de piloto de drones A1/A3.

Normalmente en el instituto vemos cada asignatura por separado: redes en una práctica, Linux en otra y scripts cortos en otra. Aquí he tenido que hacer que todo funcione junto: desplegar FOG 1.8.0 desde Hyper-V resolviendo un fallo real de memoria `OOM` y ampliando volúmenes `LVM`, sacar la red por un adaptador 2.5 Gbps sin interferir en la red del centro, comprobar en persona por qué un dron económico controlado por UDP pierde precisión dentro de una habitación, corregir reglas de firewall en Windows y programar una cola en Python para que el análisis con Gemini siga funcionando después de trabajar sin internet.

Comprobar estos problemas reales y buscarles una solución práctica me sirve directamente para mejorar mi trabajo diario manteniendo equipos y redes.

\newpage

# Bibliografía

- Canonical Ltd. (s.f.). *Ubuntu Server Documentation: Netplan, LVM y Kea DHCP*. Consultado el 17 de diciembre de 2026, de [https://ubuntu.com/server/docs](https://ubuntu.com/server/docs)
- FOG Project. (s.f.). *FOG Project Documentation: Instalación, administración PXE y clonación Multicast*. Consultado el 17 de diciembre de 2026, de [https://docs.fogproject.org/](https://docs.fogproject.org/)
- Google AI for Developers. (s.f.). *Gemini API Documentation y SDK oficial de Python (google-genai)*. Consultado el 17 de diciembre de 2026, de [https://ai.google.dev/docs](https://ai.google.dev/docs)
- I.E.S. Virgen del Carmen, Departamento de Informática. (2026). *Índice Proyecto Intermodular ASIR y Markdown explicado desde cero (v3)* [Material docente interno].
- Matplotlib Development Team. (s.f.). *Matplotlib Documentation*. Consultado el 17 de diciembre de 2026, de [https://matplotlib.org/stable/index.html](https://matplotlib.org/stable/index.html)
- Microsoft Learn. (s.f.). *Documentación técnica de Windows Server, Hyper-V y PowerShell (NetSecurity y ScheduledTasks)*. Consultado el 17 de diciembre de 2026, de [https://learn.microsoft.com/es-es/](https://learn.microsoft.com/es-es/)
- OpenCV Team. (s.f.). *OpenCV-Python Documentation: VideoCapture y procesamiento de imágenes*. Consultado el 23 de diciembre de 2026, de [https://docs.opencv.org/](https://docs.opencv.org/)
- PyFPDF / fpdf2. (s.f.). *FPDF / fpdf2 Documentation*. Consultado el 23 de diciembre de 2026, de [https://py-pdf.github.io/fpdf2/](https://py-pdf.github.io/fpdf2/)
- Python Software Foundation. (s.f.). *Python 3 Standard Library Documentation*. Consultado el 17 de diciembre de 2026, de [https://docs.python.org/3/](https://docs.python.org/3/)
- Ryze Tech / DJI. (2020). *Tello SDK 2.0 User Guide*. Consultado el 17 de diciembre de 2026, de [https://www.ryzerobotics.com/tello/downloads](https://www.ryzerobotics.com/tello/downloads)

\newpage

# Anexo I: Evidencias del despliegue de FOG Project 1.8.0 {.unnumbered}

En este anexo se recogen las capturas complementarias de la verificación de virtualización, la creación de la máquina virtual `VM1-CI-SRV-PXE01`, el diagnóstico del error de memoria (`Out of memory`) y la instalación completa de **FOG Project 1.8.0**.

**1. Verificación de virtualización por hardware en PowerShell**

![Verificación de VirtualizationFirmwareEnabled en el procesador AMD Ryzen 5 PRO 6650U](docs_img/vm_01_virt.png)

\newpage

**2. Propiedades del disco duro virtual dinámico (50 GB) en Hyper-V**

![Propiedades del disco VHDX dinámico de 50 GB para VM1-CI-SRV-PXE01](docs_img/vm_02_vhdx.png)

\newpage

**3. Preparación de la imagen ISO y orden de arranque en Hyper-V**

![Configuración de unidad DVD virtual y arranque ISO en PowerShell](docs_img/fog_01_iso.png)

\newpage

**4. Diagnóstico del error `Out of memory` (OOM Killer) con `dmesg`**

![Registros del kernel mostrando procesos detenidos por falta de memoria](docs_img/fog_03_oom.png)

\newpage

**5. Resolución en Hyper-V: ajuste de RAM mínima a 4096 MB y segundo disco preparado**

![Configuración de memoria dinámica a 4096 MB y discos virtuales en Hyper-V](docs_img/fog_04_hyperv_ram.png)

Dejé el valor de *RAM máxima* que pone Hyper-V por defecto (1048576 MB), aunque el portátil solo tiene 16 GB físicos.

\newpage

**6. Resumen de configuración del instalador `installfog.sh` (modo `standard`)**

![Resumen de parámetros de red, DHCP y HTTPS en installfog.sh](docs_img/fog_05_resumen.png)

\newpage

**7. Finalización de la instalación (`Setup complete`) y ficheros modificados**

![Confirmación de instalación completada y rutas de configuración de FOG 1.8.0](docs_img/fog_06_complete.png)

\newpage

**8. Verificación del servidor web `apache2` y puertos `80` / `443` en escucha**

![Estado activo de apache2 y puertos 80/443 abiertos con ss -tulpn](docs_img/fog_07_apache.png)