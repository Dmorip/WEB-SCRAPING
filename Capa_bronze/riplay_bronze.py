import os
import sys
import time
import json
import pandas as pd
from datetime import datetime
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

# Agregar la ruta de src al path para importar conexion
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


# Importamos el motor y la sesión desde tu archivo central
from conexion import engine, obtener_conexion

def limpiar_precio(valor):
    """
    Limpia los precios de Ripley que vienen en formato: "S/ 2,699.00"
    Maneja espacios especiales, símbolos de moneda y comas.
    Retorna float o None.
    """
    if valor is None:
        return None
    
    try:
        # Convertir a string
        valor_str = str(valor)
        
        # Remover símbolo de moneda "S/"
        valor_str = valor_str.replace("S/", "")
        
        # Remover espacios especiales (non-breaking space \xa0 y espacios normales)
        valor_str = valor_str.replace("\xa0", "").replace(" ", "")
        
        # Remover comas (separadores de miles)
        valor_str = valor_str.replace(",", "")
        
        # Remover espacios finales
        valor_str = valor_str.strip()
        
        # Si está vacío o es "0", retornar None
        if not valor_str or valor_str == "0":
            return None
        
        # Convertir a float
        return float(valor_str)
    except (ValueError, TypeError, AttributeError):
        return None

def guardar_en_postgres(df):
    """
    Inserta los datos de Ripley en la tabla común 'laptops'.
    """
    if df.empty:
        print("DataFrame de Ripley vacío. Nada que guardar.")
        return
    try:
        # Usamos el engine (no la sesión) para guardar en la BD
        df.to_sql('laptops', engine, if_exists='append', index=False)
        print(f"[OK] Ripley: {len(df)} productos guardados en la BD.")
    except Exception as e:
        print(f"[ERROR] Error al guardar Ripley en BD: {e}")

def extraer_datos_riplay():
    # URL de la sección de laptops en Ripley Perú
    url = "https://simple.ripley.com.pe/tecnologia/computadoras/laptops"

    # Configuración de Selenium
    chrome_options = Options()
    
    #--- CONFIGURACIÓN PARA SEGUNDO PLANO (HEADLESS) ---
    chrome_options.add_argument("--headless=new") # Ejecución sin ventana
    chrome_options.add_argument("--window-size=1920,1080") # Tamaño de ventana virtual para renderizado
    # --------------------------------------------------

    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--disable-software-rasterizer")
    
    # User-Agent para evitar ser detectado como bot en modo headless
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    drive = None

    try:
        print("Iniciando navegador Chrome en segundo plano...")
        drive = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
        
        # Ocultar rastro de automatización
        drive.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        print(f"Navegando a {url}...")
        drive.get(url)
        
        print("Esperando 10 segundos a que la página cargue...")
        time.sleep(10)
        
        # Scroll virtual (necesario incluso en segundo plano para activar carga perezosa)
        drive.execute_script("window.scrollBy(0, 1500);")
        time.sleep(2)
        drive.execute_script("window.scrollBy(0, 1500);")
        time.sleep(2)

        print("Extrayendo Next Data JSON...")
        html = drive.page_source
        soup = BeautifulSoup(html, "html.parser")

        next_data_script = soup.find('script', id='__NEXT_DATA__')
        raw_data = []

        if next_data_script:
            data = json.loads(next_data_script.string)
            try:
                productos = data['props']['pageProps']['findabilityProps']['data']['products']
                print(f"Se encontraron {len(productos)} productos en el JSON")

                for prod in productos:
                    marca = prod.get('brand','No disponible')
                    nombre = prod.get('name','No disponible')
                    p_ripley = prod.get('ripleyPrice')
                    p_oferta = prod.get('price')
                    p_lista = prod.get('oldPrice')

                    actual = limpiar_precio(p_ripley if p_ripley else (p_oferta if p_oferta else "0"))
                    anterior = limpiar_precio(p_lista if p_lista else (p_oferta if p_oferta else actual))
                    
                    raw_data.append({
                        "marca": marca,
                        "nombre": nombre,
                        "precio_actual": actual,
                        "precio_anterior": anterior,
                        "tienda": "Ripley",
                        "fecha_extraccion": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    })
                
            except KeyError as e:
                print(f"Error navegando el JSON de Ripley: falta la llave {e}")
        else:
            print("No se encontró el script __NEXT_DATA__ en la página.")        
        
        df_final = pd.DataFrame(raw_data)

        # Guardar en base de datos
        guardar_en_postgres(df_final)
        
        return df_final
    
    except Exception as e:
        print(f"❌ Error en Ripley: {e}")
        return pd.DataFrame()
    finally:
        if drive:
            drive.quit()

if __name__ == "__main__":
    extraer_datos_riplay()

            