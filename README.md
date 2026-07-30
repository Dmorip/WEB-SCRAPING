# Práctica Scraping de Laptops

Proyecto de scraping y análisis de precios de laptops que extrae datos de tiendas en línea, limpia los datos, los guarda en una base de datos PostgreSQL y expone métricas mediante una API REST.
- 2da parte del proyecto https://github.com/Dmorip/WEB-SCRAPING-FRONTEND.git

## Descripción

Este proyecto implementa un pipeline de datos en tres capas:

- `Capa_bronze/`: scrapers que extraen datos desde tiendas web.
- `Capa_silver/`: limpieza y transformación de datos extraídos.
- `API/main.py`: API FastAPI para consultar KPIs y estadísticas.
- `src/conexion.py`: conexión a PostgreSQL.

## Estructura del proyecto

- `API/main.py`: servidor FastAPI con endpoints para KPIs y estadísticas.
- `pipeline.py`: orquesta el scraping y la limpieza de datos.
- `Capa_bronze/`: módulos de scraping para Hiraoka, Riplay y Saga.
- `Capa_silver/`: procesamiento y limpieza de datos antes de guardarlos en la base de datos.
- `src/conexion.py`: configuración de la conexión PostgreSQL.
- `data/`: datos de salida y tablas limpias.
- `comandos_ejecucion.txt`: ejemplos de comandos para ejecutar el pipeline y la API.

## Requisitos

- Python 3.12
- PostgreSQL accessible desde la máquina donde se ejecuta el proyecto
- Navegador Chrome instalado para los scrapers basados en Selenium

## Instalación

1. Clona el repositorio o copia el proyecto a tu equipo.
2. Crea y activa un entorno virtual:

```powershell
python -m venv .venv
& .\.venv\Scripts\Activate.ps1
```

3. Instala las dependencias:

```powershell
pip install -r requirements.txt
```

4. Ajusta la configuración de la base de datos en `src/conexion.py`:

- `USER`
- `PASS`
- `HOST`
- `PORT`
- `DB_NAME`

## Uso

### Ejecutar pipeline completo

```powershell
python pipeline.py
```

Esto ejecuta los scrapers de `Capa_bronze` y luego procesa los datos en `Capa_silver`.

### Ejecutar la API

```powershell
uvicorn API.main:app --reload --host 127.0.0.1 --port 8000
```

La API estará disponible en `http://127.0.0.1:8000`.

## Endpoints disponibles

- `GET /health` - estado de la API.
- `GET /gold/kpis` - KPIs generales del dataset.
- `GET /gold/marcas` - estadísticas por marca.
- `GET /gold/procesadores` - estadísticas por procesador.
- `GET /gold/nombre_canonico` - métricas por modelo canónico.
- `GET /gold/fechas_extraccion_limpieza` - fechas de extracción y limpieza.
- `POST /run-pipeline` - disparar el pipeline desde la API.

## Notas

- Para guardar los datos en PostgreSQL, la base de datos debe existir y el usuario debe tener permisos.
- Los scrapers usan Selenium y WebDriver Manager para Chrome.
- Si hay problemas de conexión, revisa el `HOST` y el parámetro `sslmode=disable` en `src/conexion.py`.
