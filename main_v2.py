from src.amadeus import Amadeus
from src.botos3 import Botos3
from playwright.sync_api import sync_playwright
import os
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(BASE_DIR, 'data', 'data_')

# Se llenan automáticamente al conectarse al navegador
COOKIE = None
URL = None


def capturar_credenciales(page, timeout=60):
    """
    Envía un comando dummy en la consola de Amadeus y captura la cookie y URL
    del request cryptic que genera. Retorna (cookie, url).
    """
    print("[playwright] Capturando cookie y URL desde el navegador...")

    credenciales = {}

    def interceptar_request(request):
        if "cryptic;jsessionid=" in request.url and request.method == "POST":
            credenciales["url"] = request.url
            credenciales["cookie"] = request.headers.get("cookie", "")

    page.on("request", interceptar_request)

    # Buscar el input de la consola cryptic y enviar un comando dummy
    selectores = [
        'input.cryptic-input',
        'input[type="text"]',
        'textarea',
        '#commandLine',
        '[contenteditable="true"]',
    ]

    input_encontrado = None
    for selector in selectores:
        try:
            el = page.query_selector(selector)
            if el and el.is_visible():
                input_encontrado = el
                print(f"[playwright] Input encontrado: {selector}")
                break
        except Exception:
            continue

    if not input_encontrado:
        raise RuntimeError(
            "No se encontró el input de la consola de Amadeus. "
            "Asegúrate de estar logueado y en la pantalla principal."
        )

    # Escribir comando y presionar Enter
    input_encontrado.click()
    input_encontrado.fill("")
    input_encontrado.type("PV/SCLJA1200")
    page.keyboard.press("Enter")

    # Esperar a que se capture la request
    inicio = time.time()
    while "url" not in credenciales:
        if time.time() - inicio > timeout:
            raise TimeoutError(
                "No se capturó la request cryptic en el tiempo esperado. "
                "Verifica que la sesión de Amadeus esté activa."
            )
        time.sleep(0.5)

    page.remove_listener("request", interceptar_request)

    print(f"[playwright] URL capturada: {credenciales['url'][:80]}...")
    print(f"[playwright] Cookie capturada: {credenciales['cookie'][:60]}...")

    return credenciales["cookie"], credenciales["url"]


def keep_alive_playwright(page, interval=120):
    """
    Mantiene la sesión activa interactuando con la página de Amadeus
    mediante Playwright cada 'interval' segundos.
    """
    while not keep_alive_playwright.stop:
        try:
            # Hacer click en el área de la consola para simular actividad real
            selectores = [
                'input.cryptic-input',
                'input[type="text"]',
                'textarea',
                '#commandLine',
                '[contenteditable="true"]',
            ]
            for selector in selectores:
                try:
                    el = page.query_selector(selector)
                    if el and el.is_visible():
                        el.click()
                        print(f"[keep-alive] Click en consola ({time.strftime('%H:%M:%S')})")
                        break
                except Exception:
                    continue
            else:
                # Fallback: click genérico en la página
                page.mouse.click(400, 300)
                print(f"[keep-alive] Click genérico ({time.strftime('%H:%M:%S')})")

        except Exception as e:
            print(f"[keep-alive] Error: {e}")
        time.sleep(interval)

keep_alive_playwright.stop = False


def main(modo='agencia'):
    amadeus = Amadeus(OUTPUT_FILE, COOKIE, URL)
    s3 = Botos3()

    if modo.lower() == 'agencia':
        fail, total = amadeus.get_agencias_from_web()
        print("Uploading data to Redshift")
        s3.upload_file('data/data_agencias.csv', 'data_agencias.csv')
        amadeus.redshift.upload_agencias()
        print("Copying to ODS")
        amadeus.redshift.copy_redshift_to_ods()

    elif modo.lower() == 'timetable':
        return

    elif modo.lower() == 'schedule':
        fail, total = amadeus.get_schedule_from_web(weeks=10)
        s3.upload_file('data/data_schedules.csv', 'data_schedules.csv')
        amadeus.redshift.upload_schedules()

    elif modo.lower() == 'tarifa':
        fail, total = amadeus.get_tarifas_from_web()
        s3.upload_file('data/data_tarifas.csv', 'data_tarifas.csv')
        amadeus.redshift.upload_tarifas()

    elif modo.lower() == 'cuitcuil':
        amadeus.get_cuitcuil_from_web()
        s3.upload_file('data/data_cuitcuil.csv', 'data_cuitcuil.csv')
        amadeus.redshift.upload_cuitcuil()

    else:
        print("Scrapping Mode Unrecognized")

    amadeus.redshift.close()
    print("Processing done")
    return True


if __name__ == "__main__":
    # =====================================================================
    # PASO PREVIO: Abrir Chrome con remote debugging habilitado.
    # Cerrar Chrome completamente y reabrirlo con:
    #
    #   chrome.exe --remote-debugging-port=9222
    #
    # Luego hacer login manual en Amadeus (con doble factor) y volver aquí.
    # =====================================================================

    print("=" * 60)
    print("  AMADEUS SCRAPPER v2 (Playwright)")
    print("=" * 60)
    print()
    print("Prerequisitos:")
    print("  1. Chrome abierto con: chrome.exe --remote-debugging-port=9222")
    print("  2. Login manual en Amadeus completado (con 2FA)")
    print()

    input("Presiona Enter cuando estés listo para continuar...")

    with sync_playwright() as p:
        # Conectarse al Chrome que ya está abierto
        print("[playwright] Conectando al navegador...")
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
        except Exception as e:
            print(f"\nError al conectar: {e}")
            print("\nAsegúrate de que Chrome fue abierto con:")
            print("  chrome.exe --remote-debugging-port=9222")
            exit(1)

        # Buscar la pestaña de Amadeus
        amadeus_page = None
        for context in browser.contexts:
            for page in context.pages:
                if "sellingplatformconnect.amadeus.com" in page.url:
                    amadeus_page = page
                    break
            if amadeus_page:
                break

        if not amadeus_page:
            print("\nNo se encontró una pestaña de Amadeus abierta.")
            print("Abre https://www.sellingplatformconnect.amadeus.com/login/ y haz login.")
            browser.close()
            exit(1)

        print(f"[playwright] Pestaña encontrada: {amadeus_page.url[:70]}...")

        # Capturar cookie y URL automáticamente
        COOKIE, URL = capturar_credenciales(amadeus_page)

        # Iniciar keep-alive con Playwright en background
        t = threading.Thread(
            target=keep_alive_playwright,
            args=(amadeus_page,),
            daemon=True
        )
        t.start()

        print()
        print("[scrapper] Iniciando proceso...")
        print()

        # ---- Descomentar el proceso que corresponda ----
        #main("agencia")   # ~5 min descarga, ~30 min replicación ODS
        #main("tarifa")    # ~20 minutos
        main("schedule")   # 3-4 horas. Si falla Redshift: pipenv run python manualupload.py

        # Detener keep-alive
        keep_alive_playwright.stop = True

        print()
        print("[playwright] Proceso terminado. Desconectando del navegador...")
        # No cerramos el navegador, solo desconectamos
        browser.close()

    #ETL
    #1 - Pentaho el Job AmadeusMigraciones
    #2 - dbt -> pipenv run dbt run --select amadeus
    #3 - PBI