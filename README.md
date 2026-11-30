# Analisis-interaccion

Analizador de bugs de flujos IVR de Genesys Cloud. Le pegás el link de una interacción y arma un informe HTML con el recorrido de la llamada: por qué flujos pasó, qué audios sonaron y qué teclas marcó el cliente, con horarios. También marca el camino sobre el Visio del flujo.

## Uso

1. Instalar Python desde https://www.python.org/downloads/ (tildar "Add Python to PATH").
2. Doble clic en `ejecutar.bat`.
3. La primera vez carga el Client ID y el Client Secret del OAuth (quedan en `%APPDATA%\AnalizadorBugs\config.json`, fuera del repo).
4. Pegar el link de la interacción y tocar **Analizar**.

Más detalle en `LEEME.txt`.

## Archivos

| Archivo | Qué hace |
|---|---|
| `analizar_bug.py` | Ventana (Tkinter): link, consola, historial y credenciales |
| `genesys.py` | Login OAuth y lectura de la API de Genesys (solo biblioteca estándar) |
| `modelo.py` | Convierte los datos de ejecución en flujos, pasos, teclas y audios |
| `perfiles.py` | Clientes guardados (un Client ID / Secret por cliente) y su ventana |
| `informe.py` | Genera el informe HTML y el visor de Visio |
| `lib/` | pdf.js, para leer los PDF de Visio en el informe |
| `visios/` | PDF de los Visio que se cargan solos en los informes |

No se suben al repo: `informes/`, `datos_crudos/`, `historial.json` ni credenciales (ver `.gitignore`).
