"""Copia de seguridad de la base de datos (hágala cada semana).  Uso:  python respaldar.py"""
import os
import sqlite3
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
ORIGEN = os.path.join(BASE, "instance", "ticketlab.db")
DESTINO = os.path.join(BASE, "respaldos")

if __name__ == "__main__":
    if not os.path.exists(ORIGEN):
        raise SystemExit("No se encontró la base de datos. ¿Ejecutó 'flask --app run init-db'?")
    os.makedirs(DESTINO, exist_ok=True)
    archivo = os.path.join(DESTINO, f"ticketlab_{datetime.now():%Y%m%d_%H%M}.db")
    origen, copia = sqlite3.connect(ORIGEN), sqlite3.connect(archivo)
    with copia:
        origen.backup(copia)  # copia consistente aunque la aplicación esté en uso
    origen.close(); copia.close()
    print("Respaldo creado:", archivo)
