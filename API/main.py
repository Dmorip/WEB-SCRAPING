from pathlib import Path
import sys

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.conexion import obtener_conexion
from pipeline import ejecutar_pipeline_completo

app = FastAPI(
    title="Laptops Insight API",
    description="API para exponer métricas y estadísticas de laptops desde la base de datos PostgreSQL.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db() -> Session:
    db = obtener_conexion()
    if db is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
    try:
        yield db
    finally:
        db.close()


def row_to_dict(row):
    return {key: value for key, value in row._mapping.items()}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/gold/kpis")
def get_general_kpis(db: Session = Depends(get_db)):
    query = text("""
        SELECT 
        -- KPI 1: Total general de equipos
        (SELECT COUNT(*) FROM laptops_silver_clean) AS total_equipos,
                     
        -- KPI 2: Marca líder del mercado
        (SELECT marca FROM gold_stats_marcas ORDER BY total_unidades DESC LIMIT 1) AS marca_top,
        -- KPI 3: Promedio de Memoria RAM
        (SELECT ROUND(AVG(ram), 1) FROM laptops_silver_clean WHERE ram > 0) AS avg_ram,
        
        -- KPI 4: Precio promedio global actual
        (SELECT ROUND(AVG(precio_actual), 0) FROM laptops_silver_clean WHERE precio_actual > 0) AS avg_precio,
        
        -- KPI 5: Precio mínimo registrado en el mercado
        (SELECT MIN(precio_actual) FROM laptops_silver_clean WHERE precio_actual > 0) AS precio_minimo_mercado,
        
        -- KPI 6: Precio máximo registrado en el mercado
        (SELECT MAX(precio_actual) FROM laptops_silver_clean) AS precio_maximo_mercado,
        
        -- KPI 7: Tienda con mayor cantidad de stock de laptops
        (SELECT tienda FROM laptops_silver_clean GROUP BY tienda ORDER BY COUNT(*) DESC LIMIT 1) AS tienda_lider,
        
        -- KPI 8: Descuento porcentual promedio del mercado
        (SELECT ROUND(AVG(descuento_porcentaje), 1) FROM laptops_silver_clean WHERE descuento_porcentaje > 0) AS descuento_promedio_general,
        
        -- KPI 9: Promedio de almacenamiento SSD (Nuevo)
        (SELECT ROUND(AVG(ssd_gb), 0) FROM laptops_silver_clean WHERE ssd_gb > 0) AS avg_ssd;
         
        
    """)
    result = db.execute(query)
    return [row_to_dict(row) for row in result.fetchall()]


@app.get("/gold/marcas")
def get_stats_marcas(db: Session = Depends(get_db)):
    query = text("SELECT * FROM gold_stats_marcas ORDER BY total_unidades DESC")
    result = db.execute(query)
    return [row_to_dict(row) for row in result.fetchall()]


@app.get("/gold/procesadores")
def get_stats_procesadores(db: Session = Depends(get_db)):
    query = text(
        "SELECT * FROM gold_stats_procesadores WHERE cantidad > 1 ORDER BY cantidad DESC"
    )
    result = db.execute(query)
    return [row_to_dict(row) for row in result.fetchall()]

@app.get("/gold/nombre_canonico")
def get_stats_nombre_canonico(db: Session = Depends(get_db)):
    query = text("""
        SELECT 
            nombre_canonico,
            marca,
            tienda,
            fecha_extraccion,
            COUNT(*) AS cantidad,
            MIN(precio_actual) AS precio_minimo,
            MAX(precio_actual) AS precio_maximo 
        FROM laptops_silver_clean 
        GROUP BY nombre_canonico, marca, tienda, fecha_extraccion 
        ORDER BY nombre_canonico, fecha_extraccion DESC
    """)
    result = db.execute(query)
    return [row_to_dict(row) for row in result.fetchall()]


@app.get("/gold/fechas_extraccion_limpieza")
def get_stats_fechas_extraccion_limpieza(db: Session = Depends(get_db)):
    query = text("""
        SELECT DISTINCT DATE(fecha_extraccion) AS fecha_activa FROM laptops_silver_clean
        UNION
        SELECT DISTINCT DATE(fecha_limpieza) AS fecha_activa FROM laptops_silver_clean
        ORDER BY fecha_activa DESC;
    """)
    result = db.execute(query)
    return [row_to_dict(row) for row in result.fetchall()]

@app.post("/run-pipeline", tags=["Admin"])
def disparar_pipeline():
    """
    Ejecuta el proceso de Scraping y limpieza de datos (Capa Silver).
    Este proceso puede tardar varios minutos.
    """
    try:
        ejecutar_pipeline_completo()
        return {
            "status": "success",
            "message": "El pipeline de scraping y limpieza finalizó correctamente."
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error al ejecutar el pipeline: {str(e)}"
        )