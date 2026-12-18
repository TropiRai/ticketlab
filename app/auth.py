"""Inicio de sesión, cierre de sesión y cambio de contraseña."""
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from .models import User, db

bp = Blueprint("auth", __name__)

INICIO_POR_ROL = {"docente": "tickets.mis_tickets", "encargado": "tickets.panel", "consulta": "reports.reporte"}


def _destino_seguro(destino):
    """Evita redirecciones a otros sitios: solo se acepta una ruta interna."""
    if not destino:
        return None
    partes = urlparse(destino)
    return destino if not partes.netloc and not partes.scheme and destino.startswith("/") else None


@bp.route("/")
@login_required
def inicio():
    return redirect(url_for(INICIO_POR_ROL[current_user.rol]))


@bp.route("/ingresar", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("auth.inicio"))
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip().lower()
        clave = request.form.get("clave", "")
        u = User.query.filter_by(usuario=usuario).first()
        if u and u.activo and u.check_password(clave):
            login_user(u)
            if u.debe_cambiar_clave:
                return redirect(url_for("auth.cambiar_clave"))
            return redirect(_destino_seguro(request.args.get("next")) or url_for("auth.inicio"))
        flash("Usuario o contraseña incorrectos.", "danger")
    return render_template("login.html")


@bp.route("/salir", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/cuenta/clave", methods=["GET", "POST"])
@login_required
def cambiar_clave():
    if request.method == "POST":
        actual = request.form.get("actual", "")
        nueva = request.form.get("nueva", "")
        repetir = request.form.get("repetir", "")
        if not current_user.check_password(actual):
            flash("La contraseña actual no es correcta.", "danger")
        elif len(nueva) < 8:
            flash("La nueva contraseña debe tener al menos 8 caracteres.", "danger")
        elif nueva != repetir:
            flash("Las contraseñas nuevas no coinciden.", "danger")
        elif nueva == actual:
            flash("La nueva contraseña debe ser distinta de la actual.", "danger")
        else:
            current_user.set_password(nueva)
            current_user.debe_cambiar_clave = False
            db.session.commit()
            flash("Contraseña actualizada.", "success")
            return redirect(url_for("auth.inicio"))
    return render_template("cambiar_clave.html")
