import pyautogui
import time
import sys

# Tiempo en segundos entre cada doble clic (2 minutos)
INTERVALO = 120

print("El script empezará en 20 segundos. Mueve el cursor a donde quieras que haga clic.")
time.sleep(20)

try:
    while True:
        # Obtener la posición actual del cursor
        x, y = pyautogui.position()
        
        # Hacer doble clic en esa posición
        pyautogui.doubleClick(x, y)

        # Cuenta regresiva en la misma línea
        for segundos_restantes in range(INTERVALO, 0, -1):
            tiempo_formateado = time.strftime('%M:%S', time.gmtime(segundos_restantes))
            print(f"Próximo clic en: {tiempo_formateado}", end='\r')
            time.sleep(1)

except KeyboardInterrupt:
    print("\nScript detenido por el usuario.")