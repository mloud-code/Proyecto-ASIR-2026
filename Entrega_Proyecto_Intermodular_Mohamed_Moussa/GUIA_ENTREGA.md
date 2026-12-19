# Guía de entrega - Proyecto Intermodular 2º ASIR

**Alumno:** Mohamed Moussa  
**Centro:** I.E.S. Virgen del Carmen (Jaén)  
**Curso:** 2ASIR B (2026-2027)  
**GitHub:** https://github.com/mloud-code/Proyecto-ASIR-2026

## Nota para el profesor

Hola, he dejado este archivo en la carpeta principal para que sea más rápido localizar cada parte del proyecto **Plataforma de Mantenimiento: PXE e IA Cloud**.

En la raíz está directamente la memoria final en PDF (`Proyecto_ASIR_Mohamed_Moussa.pdf`) y el archivo original en Markdown (`memoria_de_proyecto_asir_2026.md`). Los scripts de Python y las imágenes los he separado en sus propias carpetas para mantener todo ordenado.

## 1. Carpetas y archivos de la entrega

```text
Entrega_Proyecto_Intermodular_Mohamed_Moussa/

├── Proyecto_ASIR_Mohamed_Moussa.pdf      # Memoria final en PDF
├── memoria_de_proyecto_asir_2026.md      # Memoria original en Markdown
├── GUIA_ENTREGA.md                       # Este archivo de guía
├── .gitignore                            # Archivos ignorados en Git
├── scripts/
│   ├── tello_agri_system_VF.py           # Script de auditoría (5 nodos), CSV y PDF con QR
│   ├── tello_udp_test.py                 # Pruebas UDP con el DJI Tello (192.168.10.1)
│   └── procesar_cola_gemini.py           # Procesa la cola de queue/ y guarda en reports/ y processed/
├── docs_img/
│   ├── Esquema_Proyecto_Mohamed_Moussa_1.png
│   ├── LOGO.png
│   ├── Muestra_Informes_Auditoría_Diagnóstico.jpg
│   ├── capt_cade_python.png
│   └── logo_castinnova.png
├── queue/                                # Carpeta local para archivos pendientes de enviar a Gemini
├── processed/                            # Carpeta local para archivos ya procesados
└── reports/                              # Carpeta local donde se guardan los informes generados
```

*(Las carpetas `queue/`, `processed/` y `reports/` van vacías en la entrega local porque se usan durante la ejecución. En GitHub no salen porque Git no sube carpetas vacías).*

## 2. Qué contiene cada archivo

- **`Proyecto_ASIR_Mohamed_Moussa.pdf`**: La memoria terminada y lista para leer, con portada, índice, tablas, esquema y capturas.
- **`memoria_de_proyecto_asir_2026.md`**: El archivo fuente en Markdown con las rutas relativas apuntando a `docs_img/`.
- **`GUIA_ENTREGA.md`**: Esta explicación rápida de la estructura y el comando de Pandoc.
- **`.gitignore`**: Lista de archivos temporales, cachés y comprimidos que no se suben al repositorio.
- **`scripts/tello_agri_system_VF.py`**: Revisa los 5 nodos del proyecto, saca los CSV y los PDF con gráficas y código QR, usando la API de Gemini (`gemini-2.5-flash`) o el modo local si no hay internet.
- **`scripts/tello_udp_test.py`**: Se conecta por UDP al DJI Tello en la red aislada `192.168.10.0/24` (puertos `8889` y `8890`) y guarda los registros en `queue/`.
- **`scripts/procesar_cola_gemini.py`**: Comprueba si hay salida por el puerto `443`, envía lo que haya en `queue/` a Gemini, guarda el informe en `reports/` y mueve el archivo original a `processed/`.
- **`docs_img/`**: Contiene el esquema de red, las capturas de VS Code, la muestra de los informes y los logos.

## 3. Comando de Pandoc para generar el PDF

Si quiere probar a generar el PDF desde el archivo Markdown, solo hay que abrir la terminal en la carpeta raíz de la entrega y ejecutar:

```powershell
pandoc memoria_de_proyecto_asir_2026.md -o Proyecto_ASIR_Mohamed_Moussa.pdf --template eisvogel --pdf-engine=xelatex --number-sections
```

*(Aviso: en Windows hay que cerrar el archivo `Proyecto_ASIR_Mohamed_Moussa.pdf` antes de lanzar el comando, si no Pandoc da error de permisos al intentar sobrescribirlo).*