from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from operacion.permisos import aplicar, rol_existe, tablas_sin_clasificar


class Command(BaseCommand):
    help = (
        "Da al usuario de la aplicación sus permisos tabla por tabla. "
        "Se corre como el dueño de la base, después de cada migrate."
    )

    def handle(self, *args, **opciones):
        faltan = tablas_sin_clasificar()
        if faltan:
            raise CommandError(
                "Tablas sin permisos definidos en operacion/permisos.py: "
                + ", ".join(sorted(faltan))
            )
        rol = settings.SARRCA_DB_USUARIO_APP
        if not rol_existe(rol):
            self.stdout.write(
                self.style.WARNING(f"El usuario {rol} no existe en esta base; no se cambió nada.")
            )
            return
        aplicar(rol)
        self.stdout.write(self.style.SUCCESS(f"Permisos de {rol} aplicados."))
