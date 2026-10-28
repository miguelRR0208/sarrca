"""Las lecturas y los límites de la norma solo se agregan: la base rechaza cualquier cambio,
venga de donde venga."""

from datetime import datetime

import pytest
from django.db import DatabaseError, connection, transaction

from calculo.models import Parametro
from lecturas.models import Lectura
from tests.integracion.ayudas import crear_sensor, llega

RECHAZO = "solo inserción"


@pytest.fixture
def lectura(db):
    llega(crear_sensor(), datetime(2026, 1, 10, 8, 5), pm25=12.0)
    return Lectura.objects.get()


def rechaza(sql, parametros=()):
    with pytest.raises(DatabaseError, match=RECHAZO), transaction.atomic():
        with connection.cursor() as cursor:
            # Las llaves foráneas de Django se revisan al final de la transacción; mientras haya
            # revisiones pendientes, PostgreSQL ni siquiera intenta el TRUNCATE.
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute(sql, parametros)


def test_una_lectura_se_puede_agregar(lectura):
    assert Lectura.objects.count() == 1


def test_una_lectura_no_se_cambia(lectura):
    with pytest.raises(DatabaseError, match=RECHAZO), transaction.atomic():
        Lectura.objects.filter(pk=lectura.pk).update(pm2_5=0)
    lectura.refresh_from_db()
    assert lectura.pm2_5 == 12.0


def test_una_lectura_no_se_borra(lectura):
    with pytest.raises(DatabaseError, match=RECHAZO), transaction.atomic():
        Lectura.objects.filter(pk=lectura.pk).delete()
    assert Lectura.objects.filter(pk=lectura.pk).exists()


def test_las_lecturas_no_se_vacian(lectura):
    rechaza("TRUNCATE lectura CASCADE")
    assert Lectura.objects.count() == 1


def test_un_limite_de_la_norma_no_se_cambia_ni_se_borra(db):
    limite = Parametro.objects.first()
    with pytest.raises(DatabaseError, match=RECHAZO), transaction.atomic():
        Parametro.objects.filter(pk=limite.pk).update(valor=0)
    with pytest.raises(DatabaseError, match=RECHAZO), transaction.atomic():
        Parametro.objects.filter(pk=limite.pk).delete()
    rechaza("TRUNCATE parametro CASCADE")
    limite_despues = Parametro.objects.get(pk=limite.pk)
    assert limite_despues.valor == limite.valor


def test_la_supresion_de_datos_personales_si_puede_cambiar_dentro_de_su_transaccion(lectura):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('sarrca.supresion', 'on', true)")
        Lectura.objects.filter(pk=lectura.pk).update(pm2_5=None)
    lectura.refresh_from_db()
    assert lectura.pm2_5 is None
