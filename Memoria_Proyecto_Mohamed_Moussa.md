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
numbersections: true
head-left: "Plataforma de Mantenimiento e IA"
head-right: " "
foot-left: "Mohamed Moussa"
foot-right: "2ASIR B (2026-2027)"
---

# Definición y justificación

## Breve descripción del Proyecto.
Este proyecto consiste en montar una infraestructura de red real y un sistema de telemetría usando un dron DJI Tello. He diseñado un entorno donde un servidor virtual despliega sistemas operativos por red (PXE) a los equipos del aula. Desde esos equipos, ejecuto un código en Python que controla el dron, recoge datos de sus sensores (batería, temperatura) y utiliza Inteligencia Artificial (Gemini) para diagnosticar posibles fallos de hardware en tiempo real.

## Finalidad y rendimiento deseado.
La finalidad es unir los conocimientos de administración de sistemas (redes, máquinas virtuales, despliegue PXE) con la programación y el hardware (IoT). El rendimiento deseado es lograr que la red sea totalmente autónoma, que el despliegue de sistemas no sature la red del centro, y que el script recoja y analice datos físicos sin interrupciones antes de que se agote la batería del dron.

## Servicios que cumplirá el sistema una vez implantado.
* **Despliegue automatizado:** Instalación de sistemas operativos a través de la red (PXE) usando FOG Project.
* **Simulación agrícola y recolección:** Vuelos cortos automatizados para recoger datos de telemetría en un archivo CSV.
* **Diagnóstico inteligente:** Envío de anomalías de hardware a la IA Cloud (Gemini API) para recibir consejos de mantenimiento en el momento.

## Evaluación de diversas soluciones alternativas.
Antes de decidirme por este modelo, me planteé otras opciones:
1. *Usar drones agrícolas reales (DJI Agras):* Descartado por su altísimo coste y la imposibilidad de hacer pruebas dentro del instituto.
2. *Hacer solo una simulación por software:* Descartado porque no me permitía enfrentarme a problemas reales de hardware ni de red física.
3. *Instalar los equipos por USB (manual):* Descartado porque, como futuro técnico ASIR, debo automatizar procesos; el arranque PXE es mucho más escalable.

## Justificación de la solución elegida.
He elegido usar Hyper-V, FOG Project, un dron Tello de segunda mano y Python porque es la solución más equilibrada. Me permite demostrar competencias avanzadas de red (virtualización y enrutamiento) y programación, manteniendo un presupuesto muy bajo. Además, integrar la IA de Gemini le da un valor tecnológico moderno al mantenimiento de hardware.

# Planificación

## Estructura general del proyecto.
Para evitar problemas técnicos y no interferir con la red del instituto, he diseñado la infraestructura en bloques totalmente independientes:

![Esquema Técnico de Arquitectura](Esquema_Proyecto_Mohamed_Moussa_1.png)

* **Host de Virtualización:** Uso mi Lenovo ThinkPad T14s con Windows 11 Pro. Dentro, usando Hyper-V, he creado la VM-1 (para FOG Project y DHCP) y la VM-2 (para ejecutar Python).
* **Capa de Red Aislada:** Saco la conexión de mi portátil por un adaptador USB-C a un switch SICSOLINK Multi-Gigabit. Esta es mi red privada (192.168.1.X).
* **Endpoints e IoT:** Al switch conecto los PCs para el arranque PXE. Por Wi-Fi, conecto el dron DJI Tello (PoC) y un sensor agrícola independiente.
* **Cloud IA:** Conexión HTTPS segura a Gemini API para consultas de diagnóstico.

## Documentación técnica necesaria.
Para construir esto sin errores, me he guiado por:
* Mi esquema de red propio (IPAM) para controlar cada IP asignada.
* Manuales oficiales de FOG Project (arranque PXE) y configuración de Virtual Switches en Hyper-V.
* Documentación de Gemini API REST para integrar consultas en formato JSON.

## Fases de ejecución.
1. **Infraestructura de Virtualización:** Activar Hyper-V en Windows y desplegar las dos máquinas virtuales (VM-1 y VM-2).
2. **Capa Física y Despliegue PXE:** Conectar el switch SICSOLINK y el adaptador USB-C. Configurar FOG Project para servir imágenes por red a los clientes.
3. **Integración IoT y Dron:** Conectar el dron Tello y el sensor agrícola a la topología.
4. **Desarrollo Lógico e IA:** Programar el script en Python con integración de la API de Gemini para analizar los logs.

## Recursos a utilizar, con presupuesto detallado:

### Humanos.
* Técnico Administrador de Sistemas (Mi trabajo en horas): 1.000,00 €

### Hardware.
* Dron DJI Tello (PoC, segunda mano): 47,50 €
* Módulo Sensor Agrícola IoT (ESP32/DHT22): 15,00 €
* Host de Virtualización (Lenovo ThinkPad T14s): 0,00 € (Propiedad).
* Switch Multi-Gigabit SICSOLINK G6402BF: 45,00 €
* Adaptador AISENS (USB-C 2.5 Gbps) y cableado Cat6a: 45,00 €
* **Total Hardware:** 152,50 €

### Software.
* Hyper-V, Ubuntu Server, Python y FOG Project (Licencias educativas/Open Source): 0,00 €
* **Total Presupuesto:** 1.152,50 €

## Criterios de calidad y seguridad.
* **Calidad:** La red PXE debe desplegar sistemas sin cortes de red. El script de Python no debe congelarse al leer sensores.
* **Seguridad de Red:** El sistema se monta en una VLAN/red física aislada.
* **Seguridad Física:** Uso obligatorio de protectores de hélices en el dron durante las simulaciones de aula.

## Normativa aplicable.
* **AESA:** Cumplimiento de las normativas básicas de seguridad de vuelo en interiores.
* **RGPD:** No se capturan imágenes de personas durante el vuelo en el aula, solo se procesan datos de telemetría (IoT).

# Ejecución/Simulación

## Elaboración de la documentación técnica.
Durante el montaje realicé configuraciones críticas:
* En **Hyper-V**, creé un "External Virtual Switch" y lo vinculé a la tarjeta física AISENS. Así consigo que la máquina de FOG reparta IPs por DHCP directamente al aula sin meterme en la red del instituto.
* En el **código de Python**, apliqué multithreading. Un hilo maneja el vuelo y otro recoge la temperatura. Si la placa supera los límites, el script manda los datos a Gemini (usando `requests.post()`) para pedir consejo de mantenimiento.

## Grado de cumplimiento de las previsiones de orden y tiempo previstas.
Se cumplieron los plazos, aunque hubo variaciones favorables. Ahorré tiempo en reparar el hardware del dron al decidir usarlo tal cual como prueba de concepto, pero invertí más horas de las previstas programando la integración de la IA en Python.

## Aplicación de criterios de calidad establecidos.
Los PCs cliente lograron arrancar el menú de FOG Project (PXE) correctamente al 100%. Además, el script generó el archivo CSV de telemetría sin pérdida de paquetes, a pesar de las limitaciones de hardware.

## Normas de seguridad aplicadas.
Aislé completamente mi switch de la red del instituto. De esta forma, mi servidor DHCP nunca dará IPs a ordenadores que no pertenezcan al proyecto. Físicamente, el vuelo se realizó en un área despejada y delimitada.

## Localización y descripción de problemas.
1. **Fallo de Enrutamiento PXE:** Al principio, los PCs cliente daban "timeout" y no encontraban el servidor TFTP.
2. **Batería Degradada:** Al ser un dron de segunda mano, la autonomía era crítica (menos de 7 minutos).
3. **Seguridad de credenciales (IA):** Escribir la clave de la API de Gemini en el código fuente era un riesgo de seguridad grave.

## Propuesta razonada de soluciones alternativas.
1. *Solución al PXE:* El fallo era un conflicto de puenteo en Hyper-V. Lo arreglé forzando a la VM-1 a usar exclusivamente el adaptador USB-C de 2.5 Gbps (AISENS).
2. *Solución a la batería:* Modifiqué el proyecto para hacer "Micro-Misiones". Añadí una función en Python que evalúa la salud de la batería y aterriza automáticamente si baja del 20%, convirtiendo un defecto en una prueba de emergencia.
3. *Solución a la clave:* Utilicé variables de entorno (`export GEMINI_API_KEY`). El código lee la clave del sistema operativo, por lo que está protegida.

## Descripción de la batería de pruebas que corroboren el buen funcionamiento del sistema.
Para validar el sistema completo, ejecuté estas pruebas:
1. **Prueba PXE Boot:** Encender dos PCs cliente a la vez. Resultado: Cargan el menú de red sin errores.
2. **Prueba de API:** Lanzar una alerta simulada de alta temperatura en Python. Resultado: Gemini responde en menos de 2 segundos con recomendaciones.
3. **Prueba de Vuelo Simulado:** El dron despega, escanea en el aire durante 60 segundos, guarda los datos en un CSV y aterriza solo.

Como prueba de éxito e integración de todo el ecosistema, se incluye a continuación la captura del entorno de desarrollo (Visual Studio Code) ejecutando el script principal `tello_agri_system_VF.py`. En la terminal integrada se observa la auditoría en tiempo real, la validación automática de los gráficos, y la exportación sin errores de los registros CSV y los 5 reportes empresariales PDF:

![Ejecución real del script tello_agri_system_VF.py y validación en la terminal de VS Code](capt_cade_python.jpg)

A continuación, se presenta una muestra visual de los informes de auditoría técnica y diagnóstico IA generados automáticamente por el sistema:

![Muestra de los Informes de Auditoría Técnica y Diagnóstico IA](Muestra_Informes_Auditoría_Diagnóstico.jpeg)

*Nota:* Cabe destacar que el contenido, los datos y las métricas que aparecen en estos reportes generados se presentan **a modo de ejemplo ilustrativo y no exhaustivo**. El motor de auditoría diseñado es altamente flexible y escalable, por lo que puede adaptarse fácilmente para diagnosticar una gama mucho más amplia de dispositivos, integrar nuevos sensores IoT o evaluar parámetros adicionales de hardware según las exigencias futuras de cualquier entorno de producción.

# Documentación del sistema

## Introducción.
Este apartado contiene las instrucciones necesarias para que cualquier persona pueda desplegar la infraestructura de virtualización, conectar el hardware y hacer funcionar la inteligencia artificial sin necesidad de conocimientos previos de programación.

## Manual de instalación.
1. En el Host (Windows 11), activar Hyper-V desde "Características de Windows".
2. Conectar el adaptador USB-C al portátil y un cable Cat6a al puerto 1 del switch SICSOLINK.
3. En Hyper-V, crear un conmutador virtual externo usando ese adaptador.
4. Crear la VM-1 (Ubuntu) con la IP estática 192.168.1.10 e instalar FOG Project.
5. Conectar los PCs cliente al switch y configurar su BIOS para que arranquen por red (PXE).

## Manual de configuración/administración.
* **Control del DHCP:** El administrador debe entrar a la web de FOG Project y asegurarse de que el rango de IPs para los PCs empieza en 192.168.1.201. Así no se pisarán con la IP estática del dron (211) ni del sensor (212).
* **Gestión de la IA:** Antes de ejecutar nada, el administrador debe cargar la clave en la terminal de Linux con el comando: `export GEMINI_API_KEY="tu_clave_secreta"`.

## Manual de usuario.
1. Revisar que el cable del instituto **no** esté conectado al switch del proyecto.
2. Colocar los protectores de hélices al dron y encenderlo en una zona plana.
3. Desde la máquina VM-2, abrir la terminal y ejecutar el comando `python tello_agri_system.py`.
4. El vuelo y el diagnóstico con IA se harán automáticamente. No interactuar con el dron hasta que las hélices se detengan.

# Evaluación del proyecto

## Grado de cumplimiento de los objetivos fijados.
El cumplimiento ha sido total (100%). Logré montar la red de despliegue PXE independiente usando mi portátil como hipervisor, conseguí que los clientes arrancaran por red, y el script de Python logró leer los sensores del dron, generar el CSV y consultar a la IA de Gemini con éxito.

## Propuesta de modificaciones o ampliaciones futuras del sistema implementado.
* **Visión Artificial:** Integrar la librería OpenCV en Python para que la cámara del dron reconozca colores y detecte plagas visualmente.
* **Panel de Control en Vivo:** Levantar una web local que muestre gráficos del vuelo en tiempo real, en lugar de revisar el archivo CSV al final.
* **Escalado de Hardware:** Ahora que la red y el código base funcionan, se podría cambiar el pequeño dron Tello por un equipo industrial agrícola (DJI Agras) sin modificar la arquitectura de red.

## Valoración personal global del proyecto.
Este proyecto intermodular ha sido el mayor reto de mi etapa académica, pero también el más enriquecedor. En ASIR solemos centrarnos mucho en los servidores y las redes clásicas. Sin embargo, enfrentarme a problemas reales (como un dron con batería degradada, o fallos de puenteo en Hyper-V) y tener que combinar virtualización física, programación IoT e Inteligencia Artificial, me ha demostrado cómo se trabaja en una consultoría tecnológica real. Ahora comprendo perfectamente que un buen administrador de redes debe ser el puente entre el hardware físico, la red lógica y los datos.

# Bibliografía
* **FOG Project.** (2026). *Documentación Oficial*. Recuperado de: https://docs.fogproject.org/
* **Google Cloud.** (2026). *Gemini API REST Documentation*. Recuperado de: https://ai.google.dev/docs
* **Python Software Foundation.** (2026). *Documentación Oficial de Python 3* (Librerías: socket, threading, requests). Recuperado de: https://docs.python.org/3/
* **Ryze Tech / DJI.** (2020). *Tello SDK 2.0 User Guide*. Recuperado de: https://www.ryzerobotics.com/tello/downloads
* **I.E.S. Virgen del Carmen (Departamento de Informática).** (2026). *Markdown explicado desde cero*. Documentación interna para la elaboración de proyectos.