"""Creación, seguimiento y atención de solicitudes."""
import time

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from . import services
from .models import ESTADOS, URGENCIAS, Categoria, Sala, Ticket, db
from .security import rol_requerido

bp = Blueprint("tickets", __name__)


def _catalogos():
    return (Categoria.query.filter_by(activa=True).order_by(Categoria.nombre).all(),
            Sala.query.filter_by(activa=True).order_by(Sala.nombre).all())


@bp.route("/tickets/nuevo", methods=["GET", "POST"])
@rol_requerido("docente", "encargado")
def nuevo():
    categorias, salas = _catalogos()
    if request.method == "POST":
        inicio = session.pop("form_inicio", None)
        segundos = int(time.time() - inicio) if inicio else None
        try:
            t = services.crear_ticket(
                current_user, request.form.get("categoria"), request.form.get("sala"),
                request.form.get("equipo"), request.form.get("descripcion"),
                request.form.get("urgencia"), segundos)
        except services.ReglaError as e:
            session["form_inicio"] = inicio or time.time()
            flash(str(e), "danger")
            return render_template("nuevo_ticket.html", categorias=categorias, salas=salas,
                                   urgencias=URGENCIAS, datos=request.form), 400
        flash(f"Aviso #{t.id} registrado. Puede seguir su estado en «Mis solicitudes».", "success")
        return redirect(url_for("tickets.detalle", ticket_id=t.id))
    session["form_inicio"] = time.time()  # se mide cuánto tarda en completar el formulario (KPI K4)
    return render_template("nuevo_ticket.html", categorias=categorias, salas=salas,
                           urgencias=URGENCIAS, datos={})


@bp.route("/mis-solicitudes")
@rol_requerido("docente", "encargado")
def mis_tickets():
    return render_template("mis_tickets.html", tickets=services.tickets_del_docente(current_user))


@bp.route("/panel")
@rol_requerido("encargado")
def panel():
    estado = request.args.get("estado", "")
    sala_id = request.args.get("sala", "")
    tickets = services.panel(estado, sala_id if sala_id.isdigit() else None)
    return render_template("panel.html", tickets=tickets, contadores=services.contadores(),
                           estados=ESTADOS, salas=Sala.query.order_by(Sala.nombre).all(),
                           estado_sel=estado, sala_sel=sala_id)


@bp.route("/tickets/<int:ticket_id>")
@login_required
def detalle(ticket_id):
    t = db.session.get(Ticket, ticket_id) or abort(404)
    if not services.puede_ver(t, current_user):
        abort(403)
    return render_template("ticket_detalle.html", t=t,
                           acciones=services.acciones_disponibles(t, current_user),
                           puede_anotar=(current_user.rol == "encargado" or
                                         (current_user.rol == "docente" and t.docente_id == current_user.id)))


@bp.route("/tickets/<int:ticket_id>/estado", methods=["POST"])
@login_required
def cambiar_estado(ticket_id):
    t = db.session.get(Ticket, ticket_id) or abort(404)
    if not services.puede_ver(t, current_user):
        abort(403)
    try:
        services.cambiar_estado(t, request.form.get("estado"), current_user, request.form.get("nota"))
        flash(f"La solicitud #{t.id} ahora está «{t.estado}».", "success")
    except services.ReglaError as e:
        flash(str(e), "danger")
    return redirect(url_for("tickets.detalle", ticket_id=t.id))


@bp.route("/tickets/<int:ticket_id>/nota", methods=["POST"])
@login_required
def agregar_nota(ticket_id):
    t = db.session.get(Ticket, ticket_id) or abort(404)
    if not services.puede_ver(t, current_user):
        abort(403)
    try:
        services.agregar_nota(t, current_user, request.form.get("nota"))
        flash("Nota agregada al historial.", "success")
    except services.ReglaError as e:
        flash(str(e), "danger")
    return redirect(url_for("tickets.detalle", ticket_id=t.id))
