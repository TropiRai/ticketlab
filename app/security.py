"""Control de acceso por rol."""
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def rol_requerido(*roles):
    """Permite el acceso solo a los roles indicados (docente, encargado, consulta)."""
    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(*args, **kwargs):
            if current_user.rol not in roles:
                abort(403)
            return vista(*args, **kwargs)
        return envoltura
    return decorador
