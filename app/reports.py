"""Reporte para la Jefa de UTP y la Dirección, y exportación a planilla."""
import csv
import io
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, Response, current_app, render_template, request

from . import services
from .models import ESTADOS
from .security import rol_requerido

bp = Blueprint("reports", __name__)


def _fechas():
    """Lee el período (desde/hasta, formato AAAA-MM-DD). «hasta» incluye el día completo."""
    def leer(txt):
        try:
            return datetime.strptime(txt, "%Y-%m-%d")
        except (TypeError, ValueError):
            return None
    desde, hasta = leer(request.args.get("desde")), leer(request.args.get("hasta"))
    return desde, (hasta + timedelta(days=1)) if hasta else None


@bp.route("/reporte")
@rol_requerido("encargado", "consulta")
def reporte():
    desde, hasta = _fechas()
    m = services.metricas(desde, hasta)
    return render_template("reporte.html", m=m, estados=ESTADOS,
                           desde=request.args.get("desde", ""), hasta=request.args.get("hasta", ""))


@bp.route("/reporte/exportar.csv")
@rol_requerido("encargado", "consulta")
def exportar():
    desde, hasta = _fechas()
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";")
    w.writerow(["id", "creado_en", "docente", "categoria", "sala", "equipo", "urgencia", "estado",
                "resuelto_en", "cerrado_en", "horas_hasta_solucion", "segundos_creacion", "historial_completo"])
    tz = ZoneInfo(current_app.config["TIMEZONE"])

    def f(d):
        return d.replace(tzinfo=timezone.utc).astimezone(tz).strftime("%Y-%m-%d %H:%M") if d else ""
    for t in services.tickets_periodo(desde, hasta):
        h = t.horas_hasta_solucion
        w.writerow([t.id, f(t.creado_en), t.docente.nombre, t.categoria.nombre, t.sala.nombre, t.equipo or "",
                    t.urgencia, t.estado, f(t.resuelto_en), f(t.cerrado_en),
                    "" if h is None else f"{h:.2f}".replace(".", ","), t.segundos_creacion or "",
                    "sí" if services.historial_completo(t) else "no"])
    # utf-8 con BOM para que Excel abra bien las tildes
    return Response("\ufeff" + salida.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=ticketlab_reporte.csv"})
