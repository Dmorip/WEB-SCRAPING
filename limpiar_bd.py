#!/usr/bin/env python
# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, 'src')
from conexion import SessionLocal
from sqlalchemy import text

session = SessionLocal()

# Eliminar registros con precios en NULL
print("[LIMPIEZA] Eliminando registros con precios NULL...")
result = session.execute(text('DELETE FROM laptops WHERE precio_actual IS NULL'))
session.commit()
print(f"[OK] {result.rowcount} registros eliminados")

# Verificar que quedó
result = session.execute(text('SELECT COUNT(*) FROM laptops'))
total = result.scalar()
print(f"Total de registros después de limpieza: {total}")

session.close()
