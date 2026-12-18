"""Configuración de TicketLab.

Los valores se pueden cambiar con variables de entorno, sin tocar el código.
"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # IMPORTANTE: en el computador de la escuela defina una clave propia:
    #   set TICKETLAB_SECRET_KEY=una-frase-larga-y-privada      (Windows)
    SECRET_KEY = os.environ.get("TICKETLAB_SECRET_KEY", "cambiar-esta-clave-en-produccion")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "TICKETLAB_DATABASE_URI",
        "sqlite:///" + os.path.join(BASE_DIR, "instance", "ticketlab.db"),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Zona horaria con que se muestran las fechas (se guardan en UTC).
    TIMEZONE = os.environ.get("TICKETLAB_TIMEZONE", "America/Santiago")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "pruebas"
