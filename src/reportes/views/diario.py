"""Reporte diario. Provisional."""

from django.http import HttpResponse


def reporte_diario(request):
    return HttpResponse("En construcción", status=501)
