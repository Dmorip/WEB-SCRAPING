#!/usr/bin/env python
# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, 'src')
from conexion import SessionLocal
import pandas as pd
from sqlalchemy import text

session = SessionLocal()

# Verificar últimos 10 registros
print("[VERIFICACION DE PRECIOS EN BD]")
print("\nUltimos 10 registros:")
result = session.execute(text('SELECT marca, nombre, precio_actual, precio_anterior, tienda FROM laptops ORDER BY fecha_extraccion DESC LIMIT 10'))
df = pd.DataFrame(result)
print(df.to_string())

# Contar totales por tienda
print("\n\nTotales por tienda:")
result = session.execute(text('SELECT tienda, COUNT(*) as cantidad FROM laptops GROUP BY tienda'))
for row in result:
    print(f"  {row[0]}: {row[1]} registros")

# Verificar NULL
print("\n\nVerificacion de valores NULL:")
result = session.execute(text('SELECT COUNT(*) FROM laptops WHERE precio_actual IS NULL'))
null_count = result.scalar()
print(f"  Registros con precio_actual NULL: {null_count}")

result = session.execute(text('SELECT COUNT(*) FROM laptops'))
total_count = result.scalar()
print(f"  Total de registros: {total_count}")

if null_count > 0:
    print(f"\n[ADVERTENCIA] Hay {null_count} registros con precio_actual en NULL")
else:
    print(f"\n[OK] Todos los precios se guardaron correctamente!")

session.close()
