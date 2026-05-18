import os
import time
import json
import sys
import pandas as pd
from datetime import datetime
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

#Agregar la ruta de src al path para importar conexion
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# Importamos el motor y la sesión desde tu archivo central
from conexion import engine, obtener_conexion


def limpiar_precio(valor):
    """
    Limpia los precios y devuelve float o None.
    Maneja formatos como listas de strings, símbolos de moneda, comas y espacios especiales.
    """
    if valor is None:
        return None

    if isinstance(valor, (list, tuple)):
        if not valor:
            return None
        return limpiar_precio(valor[0])
    
    try:
        # Convertir a string
        valor_str = str(valor)
        
        # Remover símbolo de moneda "S/"
        valor_str = valor_str.replace("S/", "")
        
        # Remover espacios especiales (non-breaking space \xa0 y espacios normales)
        valor_str = valor_str.replace("\xa0", "").replace(" ", "")
        
        # Remover comas (separadores de miles)
        valor_str = valor_str.replace(",", "")
        
        # Remover corchetes y comillas si el valor venía serializado como lista
        valor_str = valor_str.replace("[", "").replace("]", "").replace("'", "").replace('"', "")
        
        # Remover espacios finales
        valor_str = valor_str.strip()
        
        # Si está vacío o es "0", retornar None
        if not valor_str or valor_str == "0":
            return None
        
        return float(valor_str)
    except (ValueError, TypeError, AttributeError):
        return None

def guardar_en_postgres(df):
    """
    Inserta los datos de Ripley en la tabla común 'laptops'.
    """
    if df.empty:
        print("DataFrame de Saga Falabella vacío. Nada que guardar.")
        return
    try:
        # Usamos el engine (no la sesión) para guardar en la BD
        df.to_sql('laptops', engine, if_exists='append', index=False)
        print(f"[OK] Saga Falabella: {len(df)} productos guardados en la BD.")
    except Exception as e:
        print(f"[ERROR] Error al guardar Saga Falabella en BD: {e}")

def extraer_precio_robusto(prod_json):
    p_oferta = None
    p_lista = None

    # Falabella guarda los precios en una lista llamada 'prices'
    prices_list = prod_json.get('prices', [])
    
    if prices_list:
        p_map = {}
        for p in prices_list:
            # 1. Intentamos obtener el tipo/etiqueta del precio
            tipo = p.get('label') or p.get('type') or 'desconocido'
            
            # 2. Extraemos el valor (puede ser un string directo o una lista)
            raw_val = p.get('price')
            if isinstance(raw_val, list) and len(raw_val) > 0:
                val = raw_val[0]
            else:
                val = raw_val
            
            # 3. Limpiamos el valor
            precio_limpio = limpiar_precio(val)
            
            if precio_limpio:
                p_map[tipo] = precio_limpio

        # --- Lógica de Selección Inteligente ---
        # Intentamos obtener el precio de oferta (el más bajo usualmente)
        # Buscamos en todas las etiquetas posibles que usa Falabella
        p_oferta = (p_map.get('Precio CMR') or 
                    p_map.get('Precio Oferta') or 
                    p_map.get('Precio Internet') or 
                    p_map.get('internetPrice') or
                    p_map.get('eventPrice'))

        # Si p_oferta sigue siendo None, tomamos el primer precio que aparezca en el mapa
        if p_oferta is None and p_map:
            p_oferta = list(p_map.values())[0]

        # Intentamos obtener el precio de lista (el más alto)
        p_lista = p_map.get('Precio Normal') or p_map.get('normalPrice') or p_oferta

    # Respaldo final si no hay lista de precios: buscar en la raíz del producto
    if p_oferta is None:
        p_oferta = limpiar_precio(prod_json.get('price'))
    
    if p_lista is None:
        p_lista = p_oferta

    return p_oferta, p_lista

def extraer_datos_saga():
    url = "https://www.falabella.com.pe/falabella-pe/category/cat40712/Laptops"

    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    driver = None

    try:
        print("Iniciando Navegador...")
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
        driver.get(url)
        
        print("Esperando carga de la página...")
        time.sleep(10) # Aumentamos a 10 para asegurar carga completa

        soup = BeautifulSoup(driver.page_source, "html.parser")
        next_data_script = soup.find('script', id='__NEXT_DATA__')

        if not next_data_script:
            print("❌ ERROR: No se encontró el script __NEXT_DATA__.")
            return pd.DataFrame()

        data = json.loads(next_data_script.text)
        raw_data = []

        # Falabella cambia la ruta del JSON a veces. Intentamos ambas:
        products = []
        try:
            # Ruta A
            products = data['props']['pageProps']['results']
        except KeyError:
            try:
                # Ruta B (algunas versiones de la página)
                products = data['props']['pageProps']['initialState']['search']['results']
            except KeyError:
                print("❌ ERROR: No se pudo encontrar la lista de productos en el JSON.")

        if products:
            print(f"✅ Se encontraron {len(products)} productos en el JSON.")

            for prod in products:
                marca = prod.get('brand', 'Generico')
                nombre = prod.get('displayName', prod.get('name', 'Sin nombre'))

                # Usamos la función de precios que corregimos antes
                precio_actual, precio_anterior = extraer_precio_robusto(prod)

                # Solo agregamos si logramos obtener al menos el precio actual
                if precio_actual is not None:
                    raw_data.append({
                        "marca": marca,
                        "nombre": nombre,
                        "precio_actual": precio_actual,
                        "precio_anterior": precio_anterior,
                        "tienda": "Saga Falabella",
                        "fecha_extraccion": datetime.now()
                    })
        
        df_final = pd.DataFrame(raw_data)

        # --- VALIDACIÓN ANTES DE GUARDAR ---
        if not df_final.empty:
            print(f"📊 Preparado para guardar {len(df_final)} productos de Saga.")
            guardar_en_postgres(df_final)
        else:
            print("⚠️ El DataFrame está vacío después de procesar los productos. Revisa la función extraer_precio_robusto.")
        
        return df_final
    
    except Exception as e:
        print(f"❌ Error crítico en Saga: {e}")
        return pd.DataFrame()
    finally:
        if driver:
            driver.quit()

if __name__ == "__main__":
    extraer_datos_saga()