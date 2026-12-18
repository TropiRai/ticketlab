"""TicketLab: ticketera web simple para ordenar las solicitudes de soporte informático de una escuela."""
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import Flask, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect

from config import Config

from .models import User, db

login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(config_object=Config):
    app = Flask(__name__, instance_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), "instance"))
    app.config.from_object(config_object)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Inicie sesión para continuar."
    login_manager.login_message_category = "warning"

    from . import admin, auth, cli, reports, tickets
    app.register_blueprint(auth.bp)
    app.register_blueprint(tickets.bp)
    app.register_blueprint(reports.bp)
    app.register_blueprint(admin.bp)
    cli.registrar(app)

    @app.template_filter("local")
    def local(valor, formato="%d/%m/%Y %H:%M"):
        """Muestra una fecha guardada en UTC en la hora local de la escuela."""
        if valor is None:
            return "—"
        tz = ZoneInfo(app.config["TIMEZONE"])
        return valor.replace(tzinfo=timezone.utc).astimezone(tz).strftime(formato)

    @app.template_filter("duracion")
    def duracion(horas):
        if horas is None:
            return "—"
        if horas < 1:
            return f"{round(horas * 60)} min"
        if horas < 48:
            return f"{horas:.1f} h".replace(".", ",")
        return f"{horas / 24:.1f} días".replace(".", ",")

    @app.template_filter("hace")
    def hace(valor):
        if valor is None:
            return "—"
        seg = (datetime.now(timezone.utc).replace(tzinfo=None) - valor).total_seconds()
        if seg < 3600:
            return f"{max(1, int(seg // 60))} min"
        if seg < 86400:
            return f"{int(seg // 3600)} h"
        return f"{int(seg // 86400)} d"

    @app.before_request
    def exigir_cambio_de_clave():
        """Quien entra con clave temporal debe cambiarla antes de usar la aplicación."""
        if (current_user.is_authenticated and current_user.debe_cambiar_clave
                and request.endpoint not in ("auth.cambiar_clave", "auth.logout", "static")):
            return redirect(url_for("auth.cambiar_clave"))

    @app.after_request
    def cabeceras_de_seguridad(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    def error(codigo, mensaje):
        def manejador(_e):
            return render_template("error.html", codigo=codigo, mensaje=mensaje), codigo
        return manejador
    app.register_error_handler(403, error(403, "No tiene permiso para ver esta página."))
    app.register_error_handler(404, error(404, "No se encontró lo que buscaba."))

    return app


@login_manager.user_loader
def cargar_usuario(user_id):
    return db.session.get(User, int(user_id))
