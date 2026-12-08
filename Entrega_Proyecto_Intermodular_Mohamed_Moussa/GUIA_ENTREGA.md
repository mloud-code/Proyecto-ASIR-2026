# Entrega del Proyecto Intermodular — 2.º ASIR

**Autor:** Mohamed Moussa  
**Centro:** I.E.S. Virgen del Carmen (Jaén)  
**Curso:** 2ASIR B (2026–2027)  
**Repositorio:** https://github.com/mloud-code/Proyecto-ASIR-2026

---

## 1. Estructura del directorio de entrega

```text
Entrega_Proyecto_Intermodular_Mohamed_Moussa/
├── Proyecto_ASIR_Mohamed_Moussa.pdf      # Memoria final en formato PDF
├── memoria_de_proyecto_asir_2026.md      # Código fuente de la memoria en Markdown
├── README_ENTREGA.md                     # Explicación de la estructura y el comando Pandoc
├── scripts/
│   ├── tello_agri_system_VF.py           # Auditoría de 5 nodos (IT / Agro-IoT), CSV y PDF con QR
│   ├── tello_udp_test.py                 # Pruebas UDP con DJI Tello (192.168.10.1) y cola en queue
│   └── procesar_cola_gemini.py           # Procesamiento diferido de queue -> reports / processed
├── docs_img/
│   ├── Esquema_Proyecto_Mohamed_Moussa_1.png
│   ├── capt_cade_python.png
│   ├── Muestra_Informes_Auditoría_Diagnóstico.jpg
│   ├── LOGO.png
│   └── logo_castinnova.png
├── queue/                                # Registros pendientes de análisis en nube
├── processed/                            # Registros ya procesados y archivados
└── reports/                              # Informes generados desde la cola
```

---

## 2. Descripción de los archivos principales

- **`Proyecto_ASIR_Mohamed_Moussa.pdf`**: Documento final exportado listo para su lectura y evaluación.
- **`memoria_de_proyecto_asir_2026.md`**: Documento maestro redactado en Markdown con metadatos YAML, tablas, bloques de código y referencias a las imágenes en `docs_img/`.
- **`scripts/tello_agri_system_VF.py`**: Motor de diagnóstico y generación de informes CSV/PDF con gráficas y código QR, con consulta a Gemini API (`gemini-2.5-flash`) o respaldo en motor local.
- **`scripts/tello_udp_test.py`**: Comunicación UDP con el dron físico DJI Tello en la subred aislada `192.168.10.0/24` (`8889`/`8890`) y registro de sesiones en `queue`.
- **`scripts/procesar_cola_gemini.py`**: Verificación de conectividad TCP al puerto `443`, envío de registros en `queue` a Gemini API, escritura del resultado en `reports` y traslado del original a `processed`.
- **`docs_img/`**: Imágenes técnicas, capturas de ejecución, muestra de informes y logotipos utilizados en el proyecto.

---

## 3. Comando de exportación con Pandoc

Para regenerar el PDF a partir del archivo Markdown desde la carpeta raíz del proyecto:

```powershell
pandoc memoria_de_proyecto_asir_2026.md -o Proyecto_ASIR_Mohamed_Moussa.pdf --template eisvogel --pdf-engine=xelatex --number-sections
```

*(Nota: asegúrate de cerrar cualquier visor que mantenga abierto `Proyecto_ASIR_Mohamed_Moussa.pdf` antes de ejecutar el comando).*