import concurrent.futures
import os
import sys
from pathlib import Path

# Agregar la ruta de src al path para importar conexion
ROOT_DIR = Path(__file__).resolve().parents[0]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.conexion import obtener_conexion

# Importa tus funciones de scraping
from Capa_bronze.hiraoka_bronze import extraer_datos_hiraoka
from Capa_bronze.riplay_bronze import extraer_datos_riplay
from Capa_bronze.saga_bronze import extraer_datos_saga

# Importa la función de procesamiento silver
from Capa_silver.laptops_silver import procesar_datos

def ejecutar_pipeline_completo():
    print("🚀 Iniciando Pipeline de Datos...")

    # 1. Extracción en paralelo (Capa Bronze)
    scrapers = [extraer_datos_hiraoka, extraer_datos_riplay, extraer_datos_saga]

    with concurrent.futures.ThreadPoolExecutor() as executor:
        # Ejecuta todos los scrapers al mismo tiempo
        futuros = {executor.submit(s): s.__name__ for s in scrapers}
        
        for futuro in concurrent.futures.as_completed(futuros):
            nombre = futuros[futuro]
            try:
                futuro.result()  # Espera a que termine, no devuelve datos
                print(f"✅ {nombre} finalizado.")
            except Exception as e:
                print(f"❌ Error en {nombre}: {e}")

    # 2. Procesar y mover a Silver
    print("🧹 Iniciando limpieza de datos (Capa Silver)...")
    try:
        # Aquí llamas a tu función de limpieza que definimos con los regex
        procesar_datos()
        print("✨ Datos procesados y guardados en la base de datos (Silver).")
    except Exception as e:
        print(f"❌ Error en procesamiento Silver: {e}")

    print("🏁 Pipeline finalizado con éxito.")

if __name__ == "__main__":
    ejecutar_pipeline_completo()