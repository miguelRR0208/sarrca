from io import StringIO

import pytest
from django.core.management import call_command
from django.db import connection

from operacion.permisos import PERMISOS, tablas_sin_clasificar

ROL = "sarrca_prueba_permisos"


def puede(privilegio, tabla):
    with connection.cursor() as cursor:
        cursor.execute("SELECT has_table_privilege(%s, %s, %s)", [ROL, tabla, privilegio])
        return cursor.fetchone()[0]


@pytest.fixture
def rol(db, settings):
    # CREATE ROLE entra en la transacción de la prueba y se deshace al terminar
    with connection.cursor() as cursor:
        cursor.execute(f"CREATE ROLE {ROL} NOLOGIN")
    settings.SARRCA_DB_USUARIO_APP = ROL
    return ROL


def test_cada_tabla_tiene_sus_permisos():
    assert tablas_sin_clasificar() == set()


def test_la_lista_no_tiene_tablas_que_ya_no_existen(db):
    assert set(PERMISOS) <= set(connection.introspection.table_names())


def test_lecturas_y_limites_solo_se_agregan(rol):
    call_command("aplicar_permisos", stdout=StringIO())

    for tabla in ("lectura", "parametro"):
        assert puede("SELECT", tabla)
        assert puede("INSERT", tabla)
        assert not puede("UPDATE", tabla)
        assert not puede("DELETE", tabla)
        assert not puede("TRUNCATE", tabla)


def test_tablas_que_se_corrigen_y_de_trabajo(rol):
    call_command("aplicar_permisos", stdout=StringIO())

    assert puede("UPDATE", "sensor")
    assert not puede("DELETE", "sensor")
    assert puede("DELETE", "marca_recalculo")
    assert puede("SELECT", "django_migrations")
    assert not puede("INSERT", "django_migrations")


def test_quita_lo_que_sobra_y_se_puede_repetir(rol):
    with connection.cursor() as cursor:
        cursor.execute(f"GRANT ALL ON lectura TO {ROL}")

    call_command("aplicar_permisos", stdout=StringIO())
    call_command("aplicar_permisos", stdout=StringIO())

    assert not puede("DELETE", "lectura")
    assert puede("INSERT", "lectura")


def test_sin_el_usuario_avisa_y_no_hace_nada(db, settings):
    settings.SARRCA_DB_USUARIO_APP = "usuario_que_no_existe"
    salida = StringIO()

    call_command("aplicar_permisos", stdout=salida)

    assert "no existe" in salida.getvalue()
