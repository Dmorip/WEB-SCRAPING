# -*- coding: utf-8 -*-
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
import socket

# Configuración de tus credenciales
USER = "postgres"
PASS = "postgres"
HOST = "devlinux.local"  # Servidor remoto
PORT = "5432"
DB_NAME = "bd_scraping"

# Intentar resolver el hostname a IPv4 para evitar problemas con IPv6
try:
    # AF_INET fuerza IPv4, si falla usará el hostname original
    ip_address = socket.gethostbyname(HOST)
    RESOLVED_HOST = ip_address
    print(f"[INFO] HOST resuelto a IPv4: {ip_address}")
except:
    RESOLVED_HOST = HOST
    print(f"[INFO] Usando hostname original: {HOST}")

# URL de conexión para PostgreSQL deshabilitando SSL
# sslmode=disable: desactiva SSL completamente para evitar conflictos con pg_hba.conf
DATABASE_URL = f"postgresql://{USER}:{PASS}@{RESOLVED_HOST}:{PORT}/{DB_NAME}?sslmode=disable"

# Crear el motor (Engine) sin pooling para evitar problemas de conexión
engine = create_engine(
    DATABASE_URL,
    poolclass=NullPool,
    echo=False,
    connect_args={"connect_timeout": 10}
)

# Crear una fábrica de sesiones (útil para la API más adelante)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def obtener_conexion():
    """
    Retorna una sesión de conexión a la base de datos.
    """
    try:
        session = SessionLocal()
        print("[OK] Conexion a la base de datos establecida.")
        return session
    except Exception as e:
        print(f"[ERROR] Error al conectar a la base de datos: {e}")
        return None