"""Comandos de apoyo:  flask --app run init-db   y   flask --app run demo-data"""
import secrets
from datetime import timedelta

import click

from .admin import clave_temporal
from .models import Categoria, Historial, Sala, Ticket, User, db, utcnow

CATEGORIAS = ["Computador no enciende", "Sin internet o red", "Proyector o pantalla", "Impresora",
              "Teclado, mouse o monitor", "Programa o software", "Otro"]
SALAS = ["Sala de informática", "Sala de profesores", "Biblioteca", "Otra sala"]


def registrar(app):
    @app.cli.command("init-db")
    def init_db():
        """Crea las tablas, los catálogos iniciales y el usuario del encargado."""
        db.create_all()
        for nombre in CATEGORIAS:
            if not Categoria.query.filter_by(nombre=nombre).first():
                db.session.add(Categoria(nombre=nombre))
        for nombre in SALAS:
            if not Sala.query.filter_by(nombre=nombre).first():
                db.session.add(Sala(nombre=nombre))
        db.session.commit()
        if not User.query.filter_by(rol="encargado").first():
            clave = clave_temporal()
            u = User(usuario="encargado", nombre="Encargado de la sala", rol="encargado", debe_cambiar_clave=True)
            u.set_password(clave)
            db.session.add(u)
            db.session.commit()
            click.echo("Base de datos lista.")
            click.echo("Usuario: encargado")
            click.echo(f"Contraseña temporal: {clave}   (anótela; se le pedirá cambiarla al ingresar)")
        else:
            click.echo("Base de datos lista (el usuario encargado ya existía).")

    @app.cli.command("demo-data")
    def demo_data():
        """Carga usuarios y solicitudes de ejemplo para probar o demostrar (contraseña: demo1234)."""
        if Ticket.query.count():
            click.echo("Ya hay solicitudes; no se agregan datos de ejemplo.")
            return
        enc = User.query.filter_by(rol="encargado").first()
        if not enc:
            click.echo("Primero ejecute: flask --app run init-db")
            return
        usuarios = {}
        for usuario, nombre, rol in (("docente1", "Docente 1", "docente"), ("docente2", "Docente 2", "docente"),
                                     ("docente3", "Docente 3", "docente"), ("utp", "Jefa de UTP", "consulta")):
            u = User.query.filter_by(usuario=usuario).first()
            if not u:
                u = User(usuario=usuario, nombre=nombre, rol=rol)
                u.set_password("demo1234")
                db.session.add(u)
            usuarios[usuario] = u
        db.session.commit()
        cats = {c.nombre: c for c in Categoria.query.all()}
        salas = {s.nombre: s for s in Sala.query.all()}
        ahora = utcnow()
        # (docente, categoría, sala, equipo, descripción, urgencia, horas desde la creación, pasos)
        ejemplos = [
            ("docente1", "Computador no enciende", "Sala de informática", "PC 12", "No enciende desde ayer; el botón no responde.", "Alta", 2, []),
            ("docente3", "Sin internet o red", "Sala de informática", "", "No hay internet en la sala.", "Alta", 1, []),
            ("docente2", "Proyector o pantalla", "Sala de profesores", "Proyector", "El proyector no muestra imagen.", "Media", 26, [("En atención", 24, None)]),
            ("docente1", "Teclado, mouse o monitor", "Sala de informática", "PC 4", "El teclado no responde.", "Media", 50, [("En atención", 48, None)]),
            ("docente2", "Teclado, mouse o monitor", "Sala de informática", "PC 9", "El mouse falla a ratos.", "Baja", 1, []),
            ("docente3", "Impresora", "Biblioteca", "Impresora", "Atasco de papel.", "Media", 72,
             [("En atención", 70, None), ("Resuelto", 68, "Se retiró el papel atascado."), ("Cerrado", 66, "Confirmado por el docente.")]),
            ("docente1", "Proyector o pantalla", "Sala de informática", "Proyector", "Imagen con rayas.", "Baja", 96,
             [("En atención", 95, None), ("Resuelto", 90, "Se cambió el cable de video.")]),
        ]
        for doc, cat, sala, equipo, desc, urg, horas, pasos in ejemplos:
            creado = ahora - timedelta(hours=horas)
            t = Ticket(docente_id=usuarios[doc].id, categoria_id=cats[cat].id, sala_id=salas[sala].id,
                       equipo=equipo or None, descripcion=desc, urgencia=urg, estado="Nuevo",
                       creado_en=creado, segundos_creacion=60 + secrets.randbelow(60))
            db.session.add(t)
            db.session.flush()
            db.session.add(Historial(ticket_id=t.id, usuario_id=usuarios[doc].id, estado_anterior=None,
                                     estado_nuevo="Nuevo", nota="Ticket creado", fecha_hora=creado))
            anterior = "Nuevo"
            for estado, h_atras, nota in pasos:
                cuando = ahora - timedelta(hours=h_atras)
                autor = usuarios[doc] if estado == "Cerrado" else enc
                db.session.add(Historial(ticket_id=t.id, usuario_id=autor.id, estado_anterior=anterior,
                                         estado_nuevo=estado, nota=nota, fecha_hora=cuando))
                t.estado = estado
                if estado == "Resuelto":
                    t.resuelto_en = cuando
                if estado == "Cerrado":
                    t.cerrado_en = cuando
                anterior = estado
        db.session.commit()
        click.echo("Datos de ejemplo cargados. Usuarios: docente1, docente2, docente3, utp (clave demo1234).")
