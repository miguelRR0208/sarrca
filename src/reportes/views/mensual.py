"""Reporte mensual. Provisional."""

from django.http import HttpResponse

from cuentas.models import Rol
from cuentas.permisos import rol_requerido


@rol_requerido(Rol.ADMINISTRADOR)
def reporte_mensual(request):
    return HttpResponse("En construcción", status=501)


@rol_requerido(Rol.ADMINISTRADOR)
def lamina(request):
    return HttpResponse("En construcción", status=501)
