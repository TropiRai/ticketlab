"""Capa de datos de TicketLab (modelo).

Datos mínimos: solo se guarda el nombre del docente y un usuario de acceso.
No se guardan datos de estudiantes.
"""
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

ESTADOS = ("Nuevo", "En atención", "Resuelto", "Cerrado")
URGENCIAS = ("Baja", "Media", "Alta")
ROLES = ("docente", "encargado", "consulta")


def utcnow():
    """Fecha y hora actual en UTC, sin zona (así se guardan todas las fechas)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    usuario = db.Column(db.String(40), unique=True, nullable=False)
    nombre = db.Column(db.String(80), nullable=False)
    rol = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    activo = db.Column(db.Boolean, nullable=False, default=True)
    debe_cambiar_clave = db.Column(db.Boolean, nullable=False, default=False)

    def set_password(self, clave):
        self.password_hash = generate_password_hash(clave)

    def check_password(self, clave):
        return check_password_hash(self.password_hash, clave)

    @property
    def is_active(self):  # Flask-Login
        return self.activo


class Categoria(db.Model):
    __tablename__ = "categorias"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), unique=True, nullable=False)
    activa = db.Column(db.Boolean, nullable=False, default=True)


class Sala(db.Model):
    __tablename__ = "salas"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), unique=True, nullable=False)
    activa = db.Column(db.Boolean, nullable=False, default=True)


class Ticket(db.Model):
    __tablename__ = "tickets"

    id = db.Column(db.Integer, primary_key=True)
    creado_en = db.Column(db.DateTime, nullable=False, default=utcnow)
    descripcion = db.Column(db.String(500), nullable=False)
    urgencia = db.Column(db.String(10), nullable=False, default="Media")
    estado = db.Column(db.String(20), nullable=False, default="Nuevo")
    equipo = db.Column(db.String(60))
    segundos_creacion = db.Column(db.Integer)  # tiempo que tardó el docente en crear el ticket (KPI K4)
    resuelto_en = db.Column(db.DateTime)
    cerrado_en = db.Column(db.DateTime)

    docente_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    categoria_id = db.Column(db.Integer, db.ForeignKey("categorias.id"), nullable=False)
    sala_id = db.Column(db.Integer, db.ForeignKey("salas.id"), nullable=False)

    docente = db.relationship("User")
    categoria = db.relationship("Categoria")
    sala = db.relationship("Sala")
    historial = db.relationship(
        "Historial", backref="ticket", order_by="Historial.fecha_hora, Historial.id",
        cascade="all, delete-orphan",
    )

    @property
    def horas_hasta_solucion(self):
        if self.resuelto_en:
            return (self.resuelto_en - self.creado_en).total_seconds() / 3600
        return None


class Historial(db.Model):
    """Cada cambio de estado (o nota) queda registrado y no se puede borrar desde la aplicación."""
    __tablename__ = "historial_estados"

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("tickets.id"), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    estado_anterior = db.Column(db.String(20))
    estado_nuevo = db.Column(db.String(20), nullable=False)
    nota = db.Column(db.String(500))
    fecha_hora = db.Column(db.DateTime, nullable=False, default=utcnow)

    usuario = db.relationship("User")
