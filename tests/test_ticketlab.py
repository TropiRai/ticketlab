"""Pruebas funcionales de TicketLab.  Ejecutar:  python -m pytest -v"""
from datetime import timedelta

import pytest

from app import create_app, services
from app.models import Categoria, Sala, Ticket, User, db, utcnow
from config import TestConfig


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        db.session.add_all([Categoria(nombre="Computador no enciende"), Categoria(nombre="Proyector o pantalla"),
                            Sala(nombre="Sala de informática"), Sala(nombre="Biblioteca")])
        for usuario, nombre, rol in (("encargado", "Encargado", "encargado"), ("doc1", "Docente 1", "docente"),
                                     ("doc2", "Docente 2", "docente"), ("utp", "Jefa de UTP", "consulta")):
            u = User(usuario=usuario, nombre=nombre, rol=rol)
            u.set_password("clave-segura-1")
            db.session.add(u)
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def entrar(client, usuario, clave="clave-segura-1"):
    return client.post("/ingresar", data={"usuario": usuario, "clave": clave}, follow_redirects=False)


def usuario(nombre):
    return User.query.filter_by(usuario=nombre).first()


def nuevo_ticket(doc="doc1", urgencia="Media", categoria=1, sala=1, desc="No enciende el equipo"):
    return services.crear_ticket(usuario(doc), categoria, sala, "PC 12", desc, urgencia, 45)


# ---------------------------------------------------------------- acceso
def test_las_paginas_exigen_inicio_de_sesion(client):
    for ruta in ("/panel", "/reporte", "/tickets/nuevo", "/mis-solicitudes"):
        r = client.get(ruta)
        assert r.status_code == 302 and "/ingresar" in r.headers["Location"]


def test_login_correcto_e_incorrecto(client):
    assert entrar(client, "doc1", "mala").status_code == 200
    assert entrar(client, "doc1").status_code == 302


def test_el_login_ignora_redirecciones_externas(client):
    r = client.post("/ingresar?next=https://sitio-malo.com", data={"usuario": "doc1", "clave": "clave-segura-1"})
    assert "sitio-malo.com" not in r.headers["Location"]


def test_usuario_desactivado_no_puede_ingresar(client, app):
    with app.app_context():
        usuario("doc1").activo = False
        db.session.commit()
    assert entrar(client, "doc1").status_code == 200


def test_clave_temporal_obliga_a_cambiarla(client, app):
    with app.app_context():
        usuario("doc1").debe_cambiar_clave = True
        db.session.commit()
    r = entrar(client, "doc1")
    assert "/cuenta/clave" in r.headers["Location"]
    assert "/cuenta/clave" in client.get("/mis-solicitudes").headers["Location"]
    r = client.post("/cuenta/clave", data={"actual": "clave-segura-1", "nueva": "otra-clave-9", "repetir": "otra-clave-9"})
    assert r.status_code == 302
    assert client.get("/mis-solicitudes").status_code == 200


# ---------------------------------------------------------------- creación
def test_docente_crea_ticket_con_historial_y_tiempo(client, app):
    entrar(client, "doc1")
    client.get("/tickets/nuevo")
    r = client.post("/tickets/nuevo", data={"categoria": "1", "sala": "1", "equipo": "PC 12",
                                            "descripcion": "No enciende desde ayer", "urgencia": "Alta"})
    assert r.status_code == 302
    with app.app_context():
        t = Ticket.query.one()
        assert t.estado == "Nuevo" and t.urgencia == "Alta" and t.docente.usuario == "doc1"
        assert len(t.historial) == 1 and t.historial[0].estado_nuevo == "Nuevo"
        assert t.segundos_creacion is not None and t.segundos_creacion >= 0


def test_validaciones_del_formulario(client, app):
    entrar(client, "doc1")
    r = client.post("/tickets/nuevo", data={"categoria": "1", "sala": "1", "descripcion": "mal", "urgencia": "Media"})
    assert r.status_code == 400
    r = client.post("/tickets/nuevo", data={"categoria": "999", "sala": "1", "descripcion": "Descripción válida", "urgencia": "Media"})
    assert r.status_code == 400
    r = client.post("/tickets/nuevo", data={"categoria": "1", "sala": "1", "descripcion": "Descripción válida", "urgencia": "Urgentísima"})
    assert r.status_code == 400
    with app.app_context():
        assert Ticket.query.count() == 0


def test_la_consulta_no_puede_crear_tickets(client):
    entrar(client, "utp")
    assert client.get("/tickets/nuevo").status_code == 403


# ---------------------------------------------------------------- estados
def test_flujo_completo_nuevo_a_cerrado(app):
    with app.app_context():
        t = nuevo_ticket()
        enc, doc = usuario("encargado"), usuario("doc1")
        services.cambiar_estado(t, "En atención", enc)
        with pytest.raises(services.ReglaError):  # resolver exige nota
            services.cambiar_estado(t, "Resuelto", enc)
        services.cambiar_estado(t, "Resuelto", enc, "Se cambió el cable de poder")
        assert t.resuelto_en is not None
        services.cambiar_estado(t, "Cerrado", doc)
        assert t.estado == "Cerrado" and t.cerrado_en is not None
        assert [h.estado_nuevo for h in t.historial] == ["Nuevo", "En atención", "Resuelto", "Cerrado"]
        assert services.historial_completo(t)


def test_transiciones_invalidas(app):
    with app.app_context():
        t = nuevo_ticket()
        enc = usuario("encargado")
        with pytest.raises(services.ReglaError):
            services.cambiar_estado(t, "Cerrado", enc)
        with pytest.raises(services.ReglaError):
            services.cambiar_estado(t, "Inventado", enc)
        assert t.estado == "Nuevo"


def test_solo_el_dueno_confirma_y_reabre(app):
    with app.app_context():
        t = nuevo_ticket("doc1")
        enc, otro, dueno = usuario("encargado"), usuario("doc2"), usuario("doc1")
        services.cambiar_estado(t, "En atención", enc)
        services.cambiar_estado(t, "Resuelto", enc, "Reparado")
        with pytest.raises(services.ReglaError):
            services.cambiar_estado(t, "Cerrado", otro)
        with pytest.raises(services.ReglaError):  # reabrir exige nota
            services.cambiar_estado(t, "En atención", dueno)
        services.cambiar_estado(t, "En atención", dueno, "Sigue sin funcionar")
        assert t.estado == "En atención" and t.resuelto_en is None


def test_agregar_nota_queda_en_el_historial(app):
    with app.app_context():
        t = nuevo_ticket()
        services.agregar_nota(t, usuario("encargado"), "Se pidió un repuesto")
        assert t.historial[-1].nota == "Se pidió un repuesto" and t.estado == "Nuevo"
        assert services.historial_completo(t)
        with pytest.raises(services.ReglaError):
            services.agregar_nota(t, usuario("doc2"), "Intruso")


# ---------------------------------------------------------------- permisos
def test_un_docente_no_ve_solicitudes_de_otro(client, app):
    with app.app_context():
        tid = nuevo_ticket("doc1").id
    entrar(client, "doc2")
    assert client.get(f"/tickets/{tid}").status_code == 403
    assert client.get("/panel").status_code == 403
    assert client.get("/admin/usuarios").status_code == 403


def test_encargado_y_consulta_ven_todo(client, app):
    with app.app_context():
        tid = nuevo_ticket("doc1").id
    entrar(client, "utp")
    assert client.get(f"/tickets/{tid}").status_code == 200
    assert client.get("/reporte").status_code == 200
    assert client.get("/panel").status_code == 403


def test_la_consulta_no_puede_cambiar_estados(client, app):
    with app.app_context():
        tid = nuevo_ticket().id
    entrar(client, "utp")
    client.post(f"/tickets/{tid}/estado", data={"estado": "En atención"})
    with app.app_context():
        assert db.session.get(Ticket, tid).estado == "Nuevo"


# ---------------------------------------------------------------- panel y reporte
def test_el_panel_ordena_por_urgencia_y_antiguedad(app):
    with app.app_context():
        baja = nuevo_ticket(urgencia="Baja", desc="Falla de prioridad baja")
        alta = nuevo_ticket(urgencia="Alta", desc="Falla de prioridad alta")
        media = nuevo_ticket(urgencia="Media", desc="Falla de prioridad media")
        assert [t.id for t in services.panel()] == [alta.id, media.id, baja.id]


def test_el_panel_filtra_por_estado_y_sala(app):
    with app.app_context():
        a = nuevo_ticket(sala=1)
        b = nuevo_ticket(sala=2)
        services.cambiar_estado(b, "En atención", usuario("encargado"))
        assert [t.id for t in services.panel("En atención")] == [b.id]
        assert [t.id for t in services.panel("todos", 1)] == [a.id]


def test_metricas_del_reporte(app):
    with app.app_context():
        enc = usuario("encargado")
        t1, t2 = nuevo_ticket(categoria=1), nuevo_ticket(categoria=1)
        t3 = nuevo_ticket(categoria=2)
        t1.creado_en = utcnow() - timedelta(hours=10)
        db.session.commit()
        services.cambiar_estado(t1, "En atención", enc)
        services.cambiar_estado(t1, "Resuelto", enc, "Listo")
        m = services.metricas()
        assert m["total"] == 3 and m["por_estado"]["Nuevo"] == 2 and m["por_estado"]["Resuelto"] == 1
        assert m["por_categoria"][0] == ("Computador no enciende", 2)
        assert 9.9 < m["horas_medias_solucion"] < 10.1
        assert m["pct_historial_completo"] == 100
        assert m["segundos_medios_creacion"] == 45


def test_exportar_csv(client, app):
    with app.app_context():
        nuevo_ticket()
    entrar(client, "utp")
    r = client.get("/reporte/exportar.csv")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    texto = r.data.decode("utf-8-sig")
    assert texto.splitlines()[0].startswith("id;creado_en;docente")
    assert "Docente 1" in texto


# ---------------------------------------------------------------- administración
def test_encargado_crea_usuario_con_clave_temporal(client, app):
    entrar(client, "encargado")
    r = client.post("/admin/usuarios", data={"usuario": "doc3", "nombre": "Docente 3", "rol": "docente"}, follow_redirects=True)
    assert "Contraseña temporal" in r.get_data(as_text=True)
    with app.app_context():
        u = usuario("doc3")
        assert u and u.debe_cambiar_clave and u.password_hash != ""


def test_las_contrasenas_se_guardan_cifradas(app):
    with app.app_context():
        u = usuario("doc1")
        assert "clave-segura-1" not in u.password_hash and u.check_password("clave-segura-1")


def test_catalogo_no_acepta_duplicados(client, app):
    entrar(client, "encargado")
    client.post("/admin/catalogos", data={"tipo": "sala", "nombre": "Sala nueva"})
    client.post("/admin/catalogos", data={"tipo": "sala", "nombre": "Sala nueva"})
    with app.app_context():
        assert Sala.query.filter_by(nombre="Sala nueva").count() == 1
