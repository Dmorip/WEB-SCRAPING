import re
import sys
from datetime import datetime
from sqlalchemy import text
import os

# Agregar la ruta de src al path para importar conexion
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# Importamos el motor y la sesión desde tu archivo central
from conexion import engine, obtener_conexion

def normalizar_a_gb(valor, texto_completo):
    v = int(valor)
    if 'TB' in texto_completo.upper():
        return v * 1024
    return v

def extraer_almacenamiento(nombre, ram_detectada):
    # 1. Normalizar: quitar espacios entre número y unidad
    # "512 GB" -> "512GB"
    nombre = re.sub(r'(\d+)\s*(GB|TB)', r'\1\2', nombre, flags=re.IGNORECASE)

    # 2. Patrones específicos para SSD
    # Prioridad 1: Palabras clave pegadas (512SSD, 1TBSSD, 512GBSSD)
    # Prioridad 2: Si dice TB es casi seguro disco (1TB, 2TB)
    # Prioridad 3: Un número GB que NO sea el mismo que detectamos en RAM
    
    match_especifico = re.search(r'(\d+)(?:GB|TB)?(?:SSD|NVME|HDD|SÓLIDO)', nombre, re.I)
    if match_especifico:
        valor = match_especifico.group(1)
        return normalizar_a_gb(valor, match_especifico.group(0))

    # Buscar todos los "GB" o "TB" disponibles
    posibles = re.findall(r'(\d+)(GB|TB)', nombre, re.I)
    
    for val, unidad in posibles:
        capacidad = int(val) * 1024 if unidad.upper() == 'TB' else int(val)
        
        # FILTRO CRÍTICO: 
        # Si la capacidad es igual a la RAM detectada y es baja (ej. 16, 24), la saltamos
        if ram_detectada and capacidad == ram_detectada and capacidad < 64:
            continue
        
        # Si la capacidad es > 64, es muy probable que sea el SSD (ej. 128, 256, 512)
        if capacidad >= 64:
            return capacidad

    return None


def extraer_procesador(nombre):
    """Extrae el procesador del nombre del producto.

    Se utiliza el nombre ya normalizado para evitar falsos positivos
    con texto extra y mejorar coincidencias en patrones.
    """
    if not nombre:
        return None

    core_patterns = [
    # 1. Intel: Maneja "INTELCORE", "ULTRA7", "I7-14650HX" e "I5-1334U"
    r'\bintelcore\s+i[3579](?:[-\s]*\w+)*\b', # Caso INTELCORE I7...
    r'\bi[3579][-\s]*\d+\w*\b',                # Caso I5-1334U o I7-14650HX
    r'\bintel\s+ultra\s*\d+\b',               # Caso INTEL ULTRA7 (pegado o separado)
    r'\bintel\s+core\s+ultra\s*\d+(?:[-\s]*\w+)*\b', # Caso INTEL CORE ULTRA7 (pegado o separado)

    # 2. AMD: Maneja "RYZEN 5", series completas y el caso "R9-9955HX"
    r'\bamd\s+ryzen(?:\s+ai)?(?:\s+\d+\w*)*\b', # RYZEN 5, RYZEN 5 7200U...
    r'\bryzen\s+\d+\w*(?:\s+\d+\w*)*\b',        # Caso RYZEN 5 sin la palabra AMD
    r'\br[3579][-\s]*\d+\w*\b',                 # Caso R9-9955HX

    # 3. Apple NEO y Chips (M1-M9, A18 Pro, etc.)
    r'\bmacbook\s+neo\b',
    r'\bchip\s+[am]\d+(?:\s+(?:pro|max|ultra))?\b',
    r'\b[am]\d+(?:\s+(?:pro|max|ultra))?\b',

    # 4. Intel clásicos y generaciones (11VA, etc.)
    r'\b(?:intel\s+)?(?:core\s+(?:ultra\s+)?\d+|core\s+i|ci)(?:[-\s]*(?:series\s+\d+|\w+))*\b',
    r'\bi[3579]\s+\d+(?:va|ma|ra|da)\b',
    r'\bcore™\s*[\w\s]+\b'
]


    for pattern in core_patterns:
        match_core = re.search(pattern, nombre, re.IGNORECASE)
        if match_core:
            return re.sub(r'\s+', ' ', match_core.group(0)).strip().upper()

    return None


def limpiar_y_extraer(nombre_raw):
    """
    Normaliza el nombre, extrae RAM, SSD y procesador.
    """
    if not nombre_raw:
        return '', None, None, None

    nombre = re.sub(r'\s+', ' ', nombre_raw).strip()

    # Eliminar accesorios o textos extra agregados con '+'
    nombre = re.sub(r'\s*\+.*$', '', nombre)

    # Eliminar tamaño de pantalla (14.5", 16 de 16"", 15.6 pulgadas, etc.)
    nombre = re.sub(r'\b\d{1,2}\s*de\s*\d{1,2}(?:\.\d+)?\s*(?:["”]{1,2}|pulgadas|inch(?:es)?)', '', nombre, flags=re.IGNORECASE)
    nombre = re.sub(r'\b\d{1,2}(?:\.\d+)?\s*(?:["”]{1,2}|pulgadas|inch(?:es)?)', '', nombre, flags=re.IGNORECASE)
    nombre = re.sub(r'\b(?:\d{1,2}\.|\d{1,2})\s*(?:inches|inch)\b', '', nombre, flags=re.IGNORECASE)

    # Normalizar espacios
    nombre = re.sub(r'\s+', ' ', nombre).strip()

    # Eliminar restos de texto sobrante tras limpiar el tamaño de pantalla
    nombre = re.sub(r'\bde\s*(?=,|$)', '', nombre, flags=re.IGNORECASE)
    nombre = re.sub(r'\s*,\s*', ', ', nombre)
    nombre = re.sub(r'\s+', ' ', nombre).strip()
    nombre = re.sub(r',\s*$', '', nombre)

    # RAM (ej. 16GB RAM, 8 GB RAM)
    mach_ram = re.search(r'(\d+)\s*gb(?:\s*ram)?', nombre, re.IGNORECASE)
    ram = int(mach_ram.group(1)) if mach_ram else None

    # SSD/Disco usando la nueva función
    ssd = extraer_almacenamiento(nombre, ram)

    # Procesador usando la función centralizada de extracción
    core = extraer_procesador(nombre)

    nombre_estandarizado = nombre.upper()
    return nombre_estandarizado, ram, ssd, core


def create_canonical_name(row):
    """Crea un nombre canónico basado en los datos limpios del producto."""
    parts = []
    if row.get('marca'):
        parts.append(str(row['marca']).upper())
    if row.get('info'):
        parts.append(str(row['info']).upper())
    if row.get('ram'):
        parts.append(f"{row['ram']}GB")
    if row.get('ssd_gb'):
        parts.append(f"{row['ssd_gb']}GB")
    if row.get('core'):
        parts.append(str(row['core']).upper())
    return ' | '.join(parts)


def calcular_descuento(precio_actual, precio_anterior):
    """Devuelve el porcentaje de descuento entre precio anterior y actual."""
    try:
        if precio_actual is None or precio_anterior is None:
            return None
        precio_actual = float(precio_actual)
        precio_anterior = float(precio_anterior)
        if precio_anterior <= 0:
            return None
        return round((precio_anterior - precio_actual) / precio_anterior * 100, 2)
    except (TypeError, ValueError):
        return None


def crear_tabla_laptops_silver(session):
    """Crea la tabla de resultados procesados si no existe."""
    session.execute(text(
        """
        CREATE TABLE IF NOT EXISTS laptops_silver_clean (
            id INTEGER PRIMARY KEY,
            marca TEXT,
            info TEXT,
            nombre_canonico TEXT,
            precio_actual NUMERIC,
            precio_anterior NUMERIC,
            descuento_porcentaje NUMERIC,
            ssd_gb INTEGER,
            core TEXT,
            ram INTEGER,
            tienda TEXT,
            fecha_extraccion TIMESTAMP,
            fecha_limpieza TIMESTAMP
        )
        """
    ))
    session.commit()


def insertar_en_tabla(session, registros):
    """Inserta o actualiza los registros procesados en la tabla SQL."""
    insert_sql = text(
        """
        INSERT INTO laptops_silver_clean (
            id, marca, info, nombre_canonico, precio_actual, precio_anterior,
            descuento_porcentaje, ssd_gb, core, ram, tienda, fecha_extraccion, fecha_limpieza
        ) VALUES (
            :id, :marca, :info, :nombre_canonico, :precio_actual, :precio_anterior,
            :descuento_porcentaje, :ssd_gb, :core, :ram, :tienda, :fecha_extraccion, :fecha_limpieza
        )
        ON CONFLICT (id) DO UPDATE SET
            marca = EXCLUDED.marca,
            info = EXCLUDED.info,
            nombre_canonico = EXCLUDED.nombre_canonico,
            precio_actual = EXCLUDED.precio_actual,
            precio_anterior = EXCLUDED.precio_anterior,
            descuento_porcentaje = EXCLUDED.descuento_porcentaje,
            ssd_gb = EXCLUDED.ssd_gb,
            core = EXCLUDED.core,
            ram = EXCLUDED.ram,
            tienda = EXCLUDED.tienda,
            fecha_extraccion = EXCLUDED.fecha_extraccion,
            fecha_limpieza = EXCLUDED.fecha_limpieza
        """
    )

    for registro in registros:
        session.execute(insert_sql, registro)
    session.commit()


def procesar_datos():
    """
    Conecta a la BD, extrae datos de la tabla laptops, limpia los nombres,
    extrae RAM, SSD y procesador, y guarda en CSV.
    """
    try:
        session = obtener_conexion()
        if session is None:
            print("Error al conectar a la base de datos.")
            return

        query = text("SELECT * FROM laptops")
        result = session.execute(query)
        rows = result.fetchall()
        columns = result.keys()

        data = []
        fecha_limpieza = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        for row in rows:
            row_dict = dict(zip(columns, row))
            nombre_original = row_dict.get('nombre', '')
            info, ram, ssd, core = limpiar_y_extraer(nombre_original)
            nombre_canonico = create_canonical_name({
                'marca': row_dict.get('marca'),
                'info': info,
                'ram': ram,
                'ssd_gb': ssd,
                'core': core
            })
            descuento_porcentaje = calcular_descuento(
                row_dict.get('precio_actual'),
                row_dict.get('precio_anterior')
            )

            data.append({
                'id': row_dict.get('id'),
                'marca': row_dict.get('marca'),
                'info': info,
                'nombre_canonico': nombre_canonico,
                'precio_actual': row_dict.get('precio_actual'),
                'precio_anterior': row_dict.get('precio_anterior'),
                'descuento_porcentaje': descuento_porcentaje,
                'ssd_gb': ssd,
                'core': core,
                'ram': ram,
                'tienda': row_dict.get('tienda'),
                'fecha_extraccion': row_dict.get('fecha_extraccion'),
                'fecha_limpieza': fecha_limpieza
            })

        crear_tabla_laptops_silver(session)
        insertar_en_tabla(session, data)
        print(f"Total de registros procesados y guardados en BD: {len(data)}")

        session.close()

    except Exception as e:
        print(f"Error durante el procesamiento: {e}")

if __name__ == "__main__":
    procesar_datos()

