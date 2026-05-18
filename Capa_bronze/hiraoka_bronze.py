import os
import sys
import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime

# Agregar la ruta de src al path para importar conexion
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# Importamos el motor y la sesión desde tu archivo central
from conexion import engine, obtener_conexion

def limpiar_precio(precio_str):
    """
    Transforma strings como 'S/ 2,499.00' en números tipo float (2499.00).
    Si el precio no existe o es inválido, devuelve None.
    """
    if not precio_str or precio_str == "N/A":
        return None
    
    try:
        # Convertir a string si no lo es
        precio_str = str(precio_str)
        
        # Eliminamos el símbolo de moneda "S/"
        precio_str = precio_str.replace("S/", "")
        
        # Eliminamos espacios especiales (\xa0 es non-breaking space)
        precio_str = precio_str.replace("\xa0", "").replace(" ", "")
        
        # Eliminamos las comas de miles
        precio_str = precio_str.replace(",", "").strip()
        
        # Si está vacío o es "0", retornar None
        if not precio_str or precio_str == "0":
            return None
        
        return float(precio_str)
    except (ValueError, TypeError, AttributeError):
        return None
    
def guardar_en_postgres(df):
    if df.empty:
        return
    try:
        # Usamos el engine (no la sesión) para guardar en la BD
        df.to_sql('laptops', engine, if_exists='append', index=False)
        print(f"[OK] Exito: Se guardaron {len(df)} productos en la base de datos.")
    except Exception as e:
        print(f"[ERROR] Error al guardar en BD: {e}")
    
def extraer_datos_hiraoka():
    """
    Realiza el scraping de la página de Hiraoka y procesa los datos.
    """
    url = "https://hiraoka.com.pe/computo-y-tecnologia/computadoras"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
    }

    print(f"🔍 Iniciando extracción en: {url}...")

    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()  # Verifica que la respuesta sea 200 OK
        soup = BeautifulSoup(response.text, "html.parser")

        items = soup.find_all("li", class_="product-item")
        productos_lista = []

        for item in items:
            # Buscamos todos los enlaces de producto dentro del item
            links = item.find_all("a", class_="product-item-link")
            
            marca = "N/A"
            nombre = "N/A"

            # Validamos que existan links para evitar el KeyError
            if links:
                if len(links) >= 2:
                    # Caso normal: el primero es marca, el segundo nombre
                    marca = links[0].get_text(strip=True)
                    nombre = links[1].get_text(strip=True)
                else:
                    # Si solo hay uno, lo asignamos al nombre
                    nombre = links[0].get_text(strip=True)

            # --- Extracción de precios ---
            tag_precio_actual = item.find("span", {"data-price-type": "finalPrice"})
            tag_old_price = item.find("span", {"data-price-type": "oldPrice"})

            # Usamos .get_text() solo si el tag no es None
            precio_act_str = tag_precio_actual.get_text(strip=True) if tag_precio_actual else "N/A"
            precio_ant_str = tag_old_price.get_text(strip=True) if tag_old_price else "N/A"

            productos_lista.append({
                "marca": marca,
                "nombre": nombre,
                "precio_actual": limpiar_precio(precio_act_str),
                "precio_anterior": limpiar_precio(precio_ant_str),
                "tienda": "Hiraoka",
                "fecha_extraccion": datetime.now()
            })
        # Creamos el DataFrame
        df_bronze = pd.DataFrame(productos_lista)

        # --- LÍNEA DE DEBUG ---
        print(f"📊 Vista previa de los datos:\n{df_bronze.head()}")
        print(f"📏 Total de filas encontradas: {len(df_bronze)}")

        if not df_bronze.empty:
            guardar_en_postgres(df_bronze)
        else:
            print("⚠️ No se encontraron productos. Revisa selectores HTML.")
        
        return df_bronze
    
    except Exception as e:
        # Esto nos dará el error detallado en lugar de solo "0"
        import traceback
        print("❌ Error detallado:")
        print(traceback.format_exc())
        return pd.DataFrame()

if __name__ == "__main__":
    extraer_datos_hiraoka()

