"""Administración básica del encargado: usuarios y catálogos (categorías y salas)."""
import secrets

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .models import ROLES, Categoria, Sala, User, db
from .security import rol_requerido

bp = Blueprint("admin", __name__, url_prefix="/admin")


def clave_temporal():
    """Contraseña temporal legible (sin letras confusas); el usuario debe cambiarla al ingresar."""
    alfabeto = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alfabeto) for _ in range(10))


@bp.route("/usuarios", methods=["GET", "POST"])
@rol_requerido("encargado")
def usuarios():
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip().lower()
        nombre = request.form.get("nombre", "").strip()
        rol = request.form.get("rol")
        if not usuario or not nombre or rol not in ROLES:
            flash("Complete usuario, nombre y rol.", "danger")
        elif len(usuario) > 40 or len(nombre) > 80:
            flash("Usuario o nombre demasiado largo.", "danger")
        elif User.query.filter_by(usuario=usuario).first():
            flash("Ese usuario ya existe.", "danger")
        else:
            clave = clave_temporal()
            u = User(usuario=usuario, nombre=nombre, rol=rol, debe_cambiar_clave=True)
            u.set_password(clave)
            db.session.add(u)
            db.session.commit()
            flash(f"Usuario creado. Contraseña temporal (anótela, no se vuelve a mostrar): {clave}", "success")
        return redirect(url_for("admin.usuarios"))
    return render_template("usuarios.html", usuarios=User.query.order_by(User.rol, User.nombre).all(), roles=ROLES)


@bp.route("/usuarios/<int:user_id>/restablecer", methods=["POST"])
@rol_requerido("encargado")
def restablecer(user_id):
    u = db.session.get(User, user_id)
    if u:
        clave = clave_temporal()
        u.set_password(clave)
        u.debe_cambiar_clave = True
        db.session.commit()
        flash(f"Contraseña temporal de {u.usuario} (anótela, no se vuelve a mostrar): {clave}", "success")
    return redirect(url_for("admin.usuarios"))


@bp.route("/usuarios/<int:user_id>/activar", methods=["POST"])
@rol_requerido("encargado")
def activar(user_id):
    u = db.session.get(User, user_id)
    if u and u.id != current_user.id:
        u.activo = not u.activo
        db.session.commit()
        flash(f"Usuario {u.usuario} {'activado' if u.activo else 'desactivado'}.", "success")
    elif u:
        flash("No puede desactivar su propia cuenta.", "danger")
    return redirect(url_for("admin.usuarios"))


@bp.route("/catalogos", methods=["GET", "POST"])
@rol_requerido("encargado")
def catalogos():
    if request.method == "POST":
        tipo = request.form.get("tipo")
        nombre = request.form.get("nombre", "").strip()
        modelo = {"categoria": Categoria, "sala": Sala}.get(tipo)
        if not modelo or not nombre or len(nombre) > 60:
            flash("Escriba un nombre válido (hasta 60 caracteres).", "danger")
        elif modelo.query.filter_by(nombre=nombre).first():
            flash("Ese nombre ya existe.", "danger")
        else:
            db.session.add(modelo(nombre=nombre))
            db.session.commit()
            flash("Agregado al catálogo.", "success")
        return redirect(url_for("admin.catalogos"))
    return render_template("catalogos.html", categorias=Categoria.query.order_by(Categoria.nombre).all(),
                           salas=Sala.query.order_by(Sala.nombre).all())
