"""Qué puede hacer el usuario de la aplicación (la web y el worker) en cada tabla."""

from django.apps import apps
from django.db import connection, transaction

SOLO_LECTURA = ("SELECT",)
SOLO_INSERCION = ("SELECT", "INSERT")
SE_CORRIGE = ("SELECT", "INSERT", "UPDATE")
DE_TRABAJO = ("SELECT", "INSERT", "UPDATE", "DELETE")

# Toda tabla nueva tiene que aparecer aquí; si no, falla una prueba. Las de solo inserción llevan
# además sus disparadores en la migración que las crea.
PERMISOS = {
    # Mediciones y límites de la norma: solo se agregan
    "lectura": SOLO_INSERCION,
    "parametro": SOLO_INSERCION,
    # Catálogos de Django: los llena migrate
    "django_content_type": SOLO_INSERCION,
    "auth_permission": SOLO_INSERCION,
    "auth_group": SOLO_INSERCION,
    "auth_group_permissions": SOLO_INSERCION,
    # Se corrigen o se cierra su vigencia, sin borrar
    "cuenta": SE_CORRIGE,
    "colonia": SE_CORRIGE,
    "sensor": SE_CORRIGE,
    "ubicacion": SE_CORRIGE,
    "responsabilidad": SE_CORRIGE,
    "consulta_nube": SE_CORRIGE,
    "valor_calculado": SE_CORRIGE,
    # De trabajo: también se depuran
    "intento_acceso": DE_TRABAJO,
    "verificacion_sensor": DE_TRABAJO,
    "solicitud_relleno": DE_TRABAJO,
    "marca_recalculo": DE_TRABAJO,
    "django_session": DE_TRABAJO,
    # No es de un modelo, pero runserver la lee para avisar de migraciones pendientes
    "django_migrations": SOLO_LECTURA,
}


def tablas_de_modelos() -> set[str]:
    return {
        modelo._meta.db_table
        for modelo in apps.get_models(include_auto_created=True)
        if modelo._meta.managed and not modelo._meta.proxy
    }


def tablas_sin_clasificar() -> set[str]:
    return tablas_de_modelos() - PERMISOS.keys()


def rol_existe(rol: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [rol])
        return cursor.fetchone() is not None


def aplicar(rol: str) -> None:
    """Deja al rol exactamente con los permisos de la lista: primero le quita todo y después
    concede tabla por tabla, así que se puede correr las veces que sea."""
    quote = connection.ops.quote_name
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {quote(rol)}")
        for tabla, privilegios in sorted(PERMISOS.items()):
            cursor.execute(f"GRANT {', '.join(privilegios)} ON {quote(tabla)} TO {quote(rol)}")
