"""Panel de la red. Provisional."""

from django.http import HttpResponse

from cuentas.models import Rol
from cuentas.permisos import rol_requerido


@rol_requerido(Rol.ADMINISTRADOR)
def panel_red(request):
    return HttpResponse("En construcción", status=501)
