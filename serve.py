"""Servidor para usar TicketLab en la red de la escuela (Windows, Linux o macOS).

Ejecute:  python serve.py
Luego, desde otro computador o celular de la misma red:  http://IP-DEL-COMPUTADOR:8080
"""
from waitress import serve

from app import create_app

if __name__ == "__main__":
    print("TicketLab en http://0.0.0.0:8080  (Ctrl+C para detener)")
    serve(create_app(), host="0.0.0.0", port=8080, threads=4)
