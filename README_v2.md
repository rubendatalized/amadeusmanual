# Amadeus Manual Scrapper (v2 — Playwright)

Scrapper de datos desde la plataforma Amadeus Selling Platform Connect para JetSMART. Extrae información de **schedules (itinerarios)**, **tarifas**, **agencias** y **CUIT/CUIL**, y la carga a Redshift/ODS.

Esta versión usa **Playwright** para conectarse al navegador abierto, capturar cookie/URL automáticamente y mantener la sesión activa sin necesidad de autoclicker ni intervención manual.

## Requisitos

- Python 3.10
- Pipenv (`pip install pipenv`)
- Google Chrome instalado
- Archivo `config` y `credentials` de AWS en la carpeta `~/.aws/`
- Archivos de configuración en la carpeta `config/`:
  - `config/redshift.json` — credenciales de conexión a Redshift
  - `config/ods.json` — credenciales de conexión a ODS
- Carpeta `data/` existente en la raíz del proyecto (se genera automáticamente con `.gitkeep`)

## Instalación

```bash
pipenv install
pipenv run pip install playwright
pipenv run playwright install chromium
```

---

## Configuración antes de cada ejecución

### 1. Coordinar acceso con el equipo

Contactar a **Antonia Casasempere** para coordinar el uso de la cuenta. Si Anto no está disponible, su reemplazo es **Rosita González**. La cuenta no puede ser utilizada por otra persona mientras el scrapper esté corriendo.

### 2. Abrir Chrome con remote debugging

Cerrar todas las ventanas de Chrome completamente y reabrirlo con el siguiente comando:

```bash
chrome.exe --remote-debugging-port=9222
```

> Si Chrome no está en el PATH, usar la ruta completa, por ejemplo:
> `"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222`

### 3. Login manual en Amadeus

1. En el Chrome que se acaba de abrir, ir a https://www.sellingplatformconnect.amadeus.com/login/
2. Ingresar con las credenciales correspondientes (ver sección Credenciales al final).
3. Completar la autenticación de doble factor.
4. Si aparece el mensaje "forzar inicio de sesión", aceptar.
5. Verificar que la consola de Amadeus esté visible y funcional.

### 4. Ejecutar el scrapper

No es necesario capturar cookie ni URL manualmente. El script se conecta al Chrome abierto, envía un comando dummy para capturar las credenciales automáticamente, y mantiene la sesión activa mediante Playwright.

1. En `main_v2.py`, descomentar la línea del proceso que corresponda (`schedule`, `tarifa` o `agencia`) y comentar las otras dos.
2. En el archivo `src/datefunctions.py`, configurar el rango de fechas si es proceso Schedule (ver sección Proceso Schedule más abajo).
3. Ejecutar:
   ```bash
   pipenv run python main_v2.py
   ```
4. El script pedirá confirmación antes de conectarse. Presionar Enter cuando esté listo.

El script automáticamente:
- Se conecta al Chrome con la sesión de Amadeus abierta.
- Captura la cookie y URL enviando un comando en la consola.
- Inicia un thread de keep-alive que hace clic en la consola de Amadeus cada 2 minutos vía Playwright.
- Ejecuta el proceso de scrapping seleccionado.

---

## Procesos de scrapping

### Proceso Schedule (Itinerarios)

Este es el proceso principal y el que más miran los usuarios. Demora entre 3 y 4 horas.

1. En `main_v2.py`, descomentar `main("schedule")` y comentar las otras dos líneas.
2. En el archivo `src/datefunctions.py`, modificar la función `next_n_months_daily` para configurar el rango de fechas a scrappear:
   - **Corto plazo (CP):** desde mañana hasta ~2 meses en el futuro.
   - **Largo plazo (LP):** desde ~2 meses en el futuro hasta ~3 meses después de eso.
   - Ejemplo si hoy es 10 de marzo 2026: CP = 11/03 al 11/05, LP = 10/05 al 10/08.
   - Los intervalos pueden acortarse si no hay mucho tiempo disponible.
3. Ejecutar:
   ```bash
   pipenv run python main_v2.py
   ```
4. Si el progreso llega al 100% y se genera el CSV pero hay un error de conexión a Redshift, ejecutar la carga manual:
   ```bash
   pipenv run python manualupload.py
   ```

### Proceso Tarifa

Proceso corto, demora ~20 minutos. Puede correr en paralelo con Schedule.

1. En `main_v2.py`, descomentar `main("tarifa")` y comentar las otras dos líneas.
2. Ejecutar:
   ```bash
   pipenv run python main_v2.py
   ```

### Proceso Agencia

Proceso rápido de descarga (~5 minutos), pero la replicación a ODS puede demorar ~30 minutos.

1. En `main_v2.py`, descomentar `main("agencia")` y comentar las otras dos líneas.
2. Ejecutar:
   ```bash
   pipenv run python main_v2.py
   ```
3. Cuando aparezca el mensaje "Copying to ODS", el proceso puede cancelarse ya que el consumo desde ODS está descontinuado. Se recomienda ejecutar este proceso al final.

---

## Post-procesamiento (ETL)

Una vez finalizados los procesos de scrapping, se debe ejecutar la cadena ETL en este orden:

### 1. Pentaho

- **Prerequisito:** Schedule debe haber terminado. Tarifa puede correr en paralelo.
- Ejecutar el Job **"Amadeus Migraciones"** en Pentaho. Se puede ejecutar el job completo o solo el sub-job de tarifas e itinerarios.
- El job toma como input el último intervalo de fechas scrapeados, por eso depende de que Schedule termine primero.
- Este proceso mueve info de itinerarios y tarifas de JetSMART lo más fresco posible para comparar con lo scrapeado de Amadeus.

### 2. dbt

- **Prerequisito:** Schedule, Tarifa y Pentaho deben haber terminado.
- Ir al repositorio de dbt y ejecutar:
  ```bash
  pipenv run dbt run --select amadeus
  ```

### 3. Power BI

1. Ir a Power BI en la web.
2. Navegar a **Area GDS → Panel "Alertas_GDS"**.
3. Hacer clic en **Actualizar** (no hay restricción de horario).
4. Validar que la fecha de actualización del panel corresponda al día en que se corrió el scrapper.

### 4. Notificación al equipo

1. Ejecutar la siguiente query para obtener el conteo de registros:
   ```sql
   SELECT COUNT(*), versiondate
   FROM gds.am_schedule
   ORDER BY versiondate DESC
   ```
2. Quedarse con el total de registros de la última versión.
3. Avisar por el canal de Teams **"Panel Alertas GDS"** con el siguiente formato:
   > Panel actualizado con intervalo de fechas: [Inicio Schedule] a [Fin Schedule]. Se consultaron X itinerarios.

---

## Solución de problemas

| Problema | Solución |
|---|---|
| "Error al conectar" al iniciar el script | Verificar que Chrome fue abierto con `--remote-debugging-port=9222` |
| "No se encontró una pestaña de Amadeus" | Abrir Amadeus en el Chrome y hacer login antes de ejecutar el script |
| "No se encontró el input de la consola" | Verificar que estás logueado y en la pantalla principal de Amadeus |
| "No se capturó la request cryptic" | La sesión puede haber expirado. Reloguear y reintentar |
| Error "cryptic response" repetidamente | Volver a ejecutar el scrapper |
| Error de conexión a Redshift al finalizar | Ejecutar `pipenv run python manualupload.py` |
| Más de 1 semana sin actualizar | Priorizar la actualización — las agencias pueden tomar represalias si la info está desactualizada |

---

## Estructura del proyecto

```
amadeusmanual/
├── main.py                  # Punto de entrada v1 (cookie/URL manual + autoclicker)
├── main_v2.py               # Punto de entrada v2 (Playwright automático)
├── manualupload.py          # Carga manual a S3/Redshift si falla la conexión
├── Pipfile                  # Dependencias del proyecto
├── Pipfile.lock
├── README.md                # Guía v1
├── README_v2.md             # Esta guía (v2)
├── .gitignore
├── src/                     # Lógica de negocio
│   ├── amadeus.py           # Lógica de scrapping de Amadeus
│   ├── botos3.py            # Upload a S3
│   ├── redshift.py          # Conexión y carga a Redshift
│   └── datefunctions.py     # Funciones de rango de fechas
├── config/                  # Configuración (gitignored)
│   ├── redshift.json        # Credenciales Redshift
│   └── ods.json             # Credenciales ODS
├── tools/                   # Herramientas auxiliares
│   ├── autoclicker.py       # Script para mantener sesión activa (v1)
│   └── AutoClicker.exe      # Ejecutable del autoclicker (v1)
└── data/                    # CSVs generados por el scrapper (gitignored)
    ├── data_agencias.csv
    ├── data_schedules.csv
    ├── data_tarifas.csv
    └── lastdate.txt
```

---

## Diferencias entre v1 y v2

| Aspecto | v1 (`main.py`) | v2 (`main_v2.py`) |
|---|---|---|
| Captura de cookie/URL | Manual (copiar del Network tab) | Automática (Playwright intercepta la request) |
| Mantener sesión activa | Autoclicker externo (bloquea el cursor) | Playwright hace clic en la consola en background |
| Dependencia del navegador | Pestaña abierta + autoclicker encima | Pestaña abierta, Chrome con `--remote-debugging-port=9222` |
| Dependencias extra | Ninguna | `playwright` + navegador Chromium |
| Uso del computador durante scrapping | Limitado (cursor ocupado por autoclicker) | Libre (Playwright interactúa en background) |

---

## Credenciales Amadeus

**Cuenta Antonia Casasempere:**
- User: `ACASASEMPE`
- Código Seguridad: `SU`
- Oficina: `SCLJA1200`
- Password: `Jetsmart99!!`

**Cuenta Rosita González:**
- User: `RGONZALEZ`
- Código Seguridad: `SU` *(probar primero dejando este campo en blanco — por alguna razón funciona así)*
- Oficina: `SCLJA1200`
- Password: `JetSMART2026`