"""Lógica de control de TicketLab: reglas de negocio, estados y métricas.

Las vistas (blueprints) solo llaman a estas funciones; así las reglas quedan en un solo lugar
y se pueden probar sin abrir el navegador.
"""
from sqlalchemy import case, func

from .models import (ESTADOS, URGENCIAS, Categoria, Historial, Sala, Ticket, db, utcnow)

# Flujo de estados permitido
TRANSICIONES = {
    "Nuevo": {"En atención"},
    "En atención": {"Resuelto"},
    "Resuelto": {"Cerrado", "En atención"},  # cierra (docente o encargado) o se reabre
    "Cerrado": set(),
}


class ReglaError(ValueError):
    """Error de regla de negocio con un mensaje entendible para el usuario."""


# ---------------------------------------------------------------- creación
def crear_ticket(docente, categoria_id, sala_id, equipo, descripcion, urgencia, segundos=None):
    descripcion = (descripcion or "").strip()
    equipo = (equipo or "").strip() or None
    if urgencia not in URGENCIAS:
        raise ReglaError("Elija una urgencia válida.")
    if len(descripcion) < 5:
        raise ReglaError("Describa la falla en al menos 5 caracteres.")
    if len(descripcion) > 500:
        raise ReglaError("La descripción no puede superar los 500 caracteres.")
    categoria = db.session.get(Categoria, int(categoria_id)) if str(categoria_id).isdigit() else None
    sala = db.session.get(Sala, int(sala_id)) if str(sala_id).isdigit() else None
    if not categoria or not categoria.activa:
        raise ReglaError("Elija una categoría.")
    if not sala or not sala.activa:
        raise ReglaError("Elija una sala.")
    if equipo and len(equipo) > 60:
        raise ReglaError("El equipo no puede superar los 60 caracteres.")

    ticket = Ticket(docente_id=docente.id, categoria_id=categoria.id, sala_id=sala.id, equipo=equipo,
                    descripcion=descripcion, urgencia=urgencia, estado="Nuevo",
                    segundos_creacion=segundos)
    db.session.add(ticket)
    db.session.flush()
    db.session.add(Historial(ticket_id=ticket.id, usuario_id=docente.id, estado_anterior=None,
                             estado_nuevo="Nuevo", nota="Ticket creado"))
    db.session.commit()
    return ticket


# ---------------------------------------------------------------- estados
def acciones_disponibles(ticket, usuario):
    """Devuelve las acciones que el usuario puede hacer: lista de (estado_nuevo, etiqueta, nota_obligatoria)."""
    acciones = []
    es_encargado = usuario.rol == "encargado"
    es_dueno = usuario.rol == "docente" and ticket.docente_id == usuario.id
    if ticket.estado == "Nuevo" and es_encargado:
        acciones.append(("En atención", "Tomar la solicitud (En atención)", False))
    elif ticket.estado == "En atención" and es_encargado:
        acciones.append(("Resuelto", "Marcar como resuelto", True))
    elif ticket.estado == "Resuelto":
        if es_dueno:
            acciones.append(("Cerrado", "Confirmar que quedó resuelto (Cerrar)", False))
            acciones.append(("En atención", "No quedó resuelto (reabrir)", True))
        elif es_encargado:
            acciones.append(("Cerrado", "Cerrar sin confirmación del docente", True))
    return acciones


def cambiar_estado(ticket, nuevo_estado, usuario, nota=None):
    nota = (nota or "").strip() or None
    if nota and len(nota) > 500:
        raise ReglaError("La nota no puede superar los 500 caracteres.")
    if nuevo_estado not in ESTADOS or nuevo_estado not in TRANSICIONES[ticket.estado]:
        raise ReglaError(f"No se puede pasar de «{ticket.estado}» a «{nuevo_estado}».")
    permitida = {a[0]: a for a in acciones_disponibles(ticket, usuario)}.get(nuevo_estado)
    if not permitida:
        raise ReglaError("Usted no puede realizar este cambio de estado.")
    if permitida[2] and not nota:
        raise ReglaError("Escriba una nota: debe quedar registro de lo realizado.")

    anterior = ticket.estado
    ahora = utcnow()
    ticket.estado = nuevo_estado
    if nuevo_estado == "Resuelto":
        ticket.resuelto_en = ahora
    elif nuevo_estado == "Cerrado":
        ticket.cerrado_en = ahora
    elif nuevo_estado == "En atención" and anterior == "Resuelto":  # reabierto
        ticket.resuelto_en = None
    db.session.add(Historial(ticket_id=ticket.id, usuario_id=usuario.id, estado_anterior=anterior,
                             estado_nuevo=nuevo_estado, nota=nota, fecha_hora=ahora))
    db.session.commit()
    return ticket


def agregar_nota(ticket, usuario, nota):
    nota = (nota or "").strip()
    if not nota:
        raise ReglaError("Escriba la nota.")
    if len(nota) > 500:
        raise ReglaError("La nota no puede superar los 500 caracteres.")
    es_dueno = usuario.rol == "docente" and ticket.docente_id == usuario.id
    if usuario.rol != "encargado" and not es_dueno:
        raise ReglaError("Usted no puede agregar notas a esta solicitud.")
    db.session.add(Historial(ticket_id=ticket.id, usuario_id=usuario.id, estado_anterior=ticket.estado,
                             estado_nuevo=ticket.estado, nota=nota))
    db.session.commit()


# ---------------------------------------------------------------- consultas
def puede_ver(ticket, usuario):
    return usuario.rol in ("encargado", "consulta") or ticket.docente_id == usuario.id


def tickets_del_docente(usuario):
    return Ticket.query.filter_by(docente_id=usuario.id).order_by(Ticket.creado_en.desc()).all()


def panel(estado="", sala_id=None):
    """Tickets para el panel del encargado, ordenados por urgencia y antigüedad.

    estado: "" = activos (todos menos Cerrado), "todos", o un estado específico.
    """
    orden_urgencia = case((Ticket.urgencia == "Alta", 3), (Ticket.urgencia == "Media", 2), else_=1)
    q = Ticket.query
    if estado == "":
        q = q.filter(Ticket.estado != "Cerrado")
    elif estado in ESTADOS:
        q = q.filter(Ticket.estado == estado)
    if sala_id:
        q = q.filter(Ticket.sala_id == int(sala_id))
    return q.order_by(orden_urgencia.desc(), Ticket.creado_en.asc()).all()


def contadores():
    filas = db.session.query(Ticket.estado, func.count(Ticket.id)).group_by(Ticket.estado).all()
    cuenta = {e: 0 for e in ESTADOS}
    cuenta.update(dict(filas))
    return cuenta


def _filtrar_periodo(q, desde=None, hasta=None):
    if desde:
        q = q.filter(Ticket.creado_en >= desde)
    if hasta:
        q = q.filter(Ticket.creado_en < hasta)
    return q


def tickets_periodo(desde=None, hasta=None):
    return _filtrar_periodo(Ticket.query, desde, hasta).order_by(Ticket.creado_en).all()


def historial_completo(ticket):
    """Un ticket tiene historial completo si empieza en «Nuevo» y su último registro coincide con su estado."""
    h = ticket.historial
    return bool(h) and h[0].estado_nuevo == "Nuevo" and h[-1].estado_nuevo == ticket.estado


def metricas(desde=None, hasta=None):
    """Indicadores para el reporte de la UTP y para el cuadro de mando (KPI K4, K6, K7, K8)."""
    tickets = tickets_periodo(desde, hasta)
    total = len(tickets)
    por_estado = {e: 0 for e in ESTADOS}
    por_categoria = {}
    por_sala = {}
    for t in tickets:
        por_estado[t.estado] += 1
        por_categoria[t.categoria.nombre] = por_categoria.get(t.categoria.nombre, 0) + 1
        por_sala[t.sala.nombre] = por_sala.get(t.sala.nombre, 0) + 1
    horas = [t.horas_hasta_solucion for t in tickets if t.horas_hasta_solucion is not None]
    segs = [t.segundos_creacion for t in tickets if t.segundos_creacion is not None]
    completos = sum(1 for t in tickets if historial_completo(t))
    return {
        "total": total,
        "por_estado": por_estado,
        "por_categoria": sorted(por_categoria.items(), key=lambda x: (-x[1], x[0])),
        "por_sala": sorted(por_sala.items(), key=lambda x: (-x[1], x[0])),
        "recurrentes": [(n, c) for n, c in sorted(por_categoria.items(), key=lambda x: (-x[1], x[0])) if c >= 3],
        "horas_medias_solucion": (sum(horas) / len(horas)) if horas else None,
        "n_resueltos": len(horas),
        "segundos_medios_creacion": (sum(segs) / len(segs)) if segs else None,
        "pct_historial_completo": (100 * completos / total) if total else None,
    }
