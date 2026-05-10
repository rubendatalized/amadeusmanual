# Amadeus Manual Scrapper

Scrapper de datos desde la plataforma Amadeus Selling Platform Connect para JetSMART. Extrae información de **schedules (itinerarios)**, **tarifas**, **agencias** y **CUIT/CUIL**, y la carga a Redshift/ODS.

## Requisitos

- Python 3.10
- Pipenv (`pip install pipenv`)
- Archivo `config` y `credentials` de AWS en la carpeta `~/.aws/`
- Archivos de configuración en la carpeta `config/`:
  - `config/redshift.json` — credenciales de conexión a Redshift
  - `config/ods.json` — credenciales de conexión a ODS
- Carpeta `data/` existente en la raíz del proyecto (se genera automáticamente con `.gitkeep`)

## Instalación

```bash
pipenv install
```

---

## Configuración antes de cada ejecución

Antes de correr cualquier proceso es necesario obtener la cookie y URL de sesión de Amadeus. Este paso debe repetirse cada vez que se inicia una nueva sesión.

### 1. Coordinar acceso con el equipo

Contactar a **Antonia Casasempere** para coordinar el uso de la cuenta. Si Anto no está disponible, su reemplazo es **Rosita González**. La cuenta no puede ser utilizada por otra persona mientras el scrapper esté corriendo.

### 2. Login en Amadeus

Ingresar a Amadeus Selling Platform Connect en https://www.sellingplatformconnect.amadeus.com/login/ con las credenciales correspondientes (ver sección Credenciales al final). Coordinar el login con factor de doble autenticación. Si aparece el mensaje "forzar inicio de sesión", aceptar.

### 3. Capturar la request desde el navegador

1. Abrir el inspector de Chrome con `Ctrl + Shift + I` y posicionarse en la pestaña **Network**.
2. En la consola de Amadeus enviar cualquier comando, por ejemplo: `PV/SCLJA1200`.
3. En el inspector, buscar la request que empieza con `cryptic;jsessionid=...`.
4. Click derecho en esa request → **Copy → Copy as fetch (Node.js)**.
5. Pegar el resultado en `request_help.txt` o cualquier archivo de texto.

### 4. Actualizar main.py

Del texto copiado, extraer dos valores y pegarlos en las variables del archivo `main.py`:

- **`url`** — la URL completa que aparece al inicio del fetch.
- **`cookie`** — el valor del header `cookie` dentro de la request.

### 5. Mantener la sesión activa

La sesión de Amadeus se desconecta tras ~10 minutos de inactividad. La pestaña del navegador debe permanecer abierta durante todo el proceso. Para evitar la desconexión hay dos opciones:

- **Autoclicker (recomendado)**: ejecutar `tools/AutoClicker.exe` (o `python tools/autoclicker.py`) que hace doble clic cada 2 minutos en la posición del cursor. Al ejecutar, posicionar el cursor sobre la consola de Amadeus dentro de los 20 segundos iniciales. La ventana de desconexión es de aproximadamente 10 minutos.
- **Manual**: hacer clic periódicamente en la consola de Amadeus.

> Si aparece un mensaje pidiendo reingresar contraseña, el scrapper empezará a fallar. En ese caso hay que reiniciar el proceso, pero **no** es necesario obtener la URL y cookie de nuevo.

---

## Ejecución de los procesos

En `main.py` hay tres llamadas a `main()` comentadas/descomentadas. Activar solo la que corresponda al proceso que se va a ejecutar.

### Proceso Schedule (Itinerarios)

Este es el proceso principal y el que más miran los usuarios. Demora entre 3 y 4 horas y hay que estar pendiente.

1. En `main.py`, descomentar `main("schedule")` y comentar las otras dos líneas.
2. En el archivo `src/datefunctions.py`, modificar la función `next_n_months_daily` para configurar el rango de fechas a scrappear:
   - **Corto plazo (CP):** desde mañana hasta ~2 meses en el futuro.
   - **Largo plazo (LP):** desde ~2 meses en el futuro hasta ~3 meses después de eso.
   - Ejemplo si hoy es 10 de marzo 2026: CP = 11/03 al 11/05, LP = 10/05 al 10/08.
   - Los intervalos pueden acortarse si no hay mucho tiempo disponible.
3. Ejecutar:
   ```bash
   pipenv run python main.py
   ```
4. Esperar a que termine. Si el progreso llega al 100% y se genera el CSV pero hay un error de conexión a Redshift (la conexión se cerró por el tiempo), ejecutar la carga manual:
   ```bash
   pipenv run python manualupload.py
   ```

### Proceso Tarifa

Proceso corto, demora ~20 minutos. Puede correr en paralelo con Schedule.

1. En `main.py`, descomentar `main("tarifa")` y comentar las otras dos líneas.
2. Ejecutar:
   ```bash
   pipenv run python main.py
   ```

### Proceso Agencia

Proceso rápido de descarga (~5 minutos), pero la replicación a ODS puede demorar ~30 minutos.

1. En `main.py`, descomentar `main("agencia")` y comentar las otras dos líneas.
2. Ejecutar:
   ```bash
   pipenv run python main.py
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
| Error "cryptic response" repetidamente | Volver a ejecutar el scrapper |
| Error de conexión a Redshift al finalizar | Ejecutar `pipenv run python manualupload.py` |
| Sesión de Amadeus expirada | Reiniciar el proceso. No es necesario obtener URL/cookie nuevamente |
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
├── README.md                # Esta guía (v1)
├── README_v2.md             # Guía v2 (Playwright)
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