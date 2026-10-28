import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from cuentas.models import Cuenta, Estado, Origen, Rol
from cuentas.services import (
    VERSION_AVISO_PRIVACIDAD,
    AvisoPrivacidadNoAceptado,
    CorreoYaRegistrado,
    registrar_vecino,
)
from sensores.models import Colonia

pytestmark = pytest.mark.django_db

CONTRASENA = "clave-segura-2026"


@pytest.fixture
def colonia():
    return Colonia.objects.create(nombre="Centro", municipio="Zacatecas")


def _registrar(colonia, **cambios):
    datos = {
        "nombre": "Ana Pérez",
        "correo": " Ana@Correo.com ",
        "contrasena": CONTRASENA,
        "colonia": colonia,
        "acepta_aviso_privacidad": True,
    }
    datos.update(cambios)
    return registrar_vecino(**datos)


def _datos_formulario(colonia, **cambios):
    datos = {
        "nombre": "Ana Pérez",
        "correo": "ana@correo.com",
        "colonia": colonia.pk,
        "contrasena": CONTRASENA,
        "confirmar_contrasena": CONTRASENA,
        "acepta_aviso_privacidad": "on",
    }
    datos.update(cambios)
    return datos


# --- Servicio ---------------------------------------------------------------------------------


def test_crea_vecino_sin_sensor_por_validar_de_registro_propio(colonia):
    cuenta = _registrar(colonia)
    assert cuenta.correo == "ana@correo.com"
    assert cuenta.rol == Rol.VECINO_SIN_SENSOR
    assert cuenta.estado == Estado.POR_VALIDAR
    assert cuenta.origen == Origen.REGISTRO_PROPIO
    assert cuenta.colonia == colonia
    assert cuenta.is_active


def test_guarda_version_y_fecha_del_aviso(colonia):
    cuenta = _registrar(colonia)
    assert cuenta.aviso_privacidad_version == VERSION_AVISO_PRIVACIDAD
    assert cuenta.aviso_privacidad_aceptado_en is not None


def test_sin_aceptar_el_aviso_no_se_crea_cuenta(colonia):
    with pytest.raises(AvisoPrivacidadNoAceptado):
        _registrar(colonia, acepta_aviso_privacidad=False)
    assert Cuenta.objects.count() == 0


def test_contrasena_corta_se_rechaza(colonia):
    with pytest.raises(ValidationError):
        _registrar(colonia, contrasena="corta")
    assert Cuenta.objects.count() == 0


def test_correo_repetido_se_rechaza_sin_importar_mayusculas(colonia):
    _registrar(colonia)
    with pytest.raises(CorreoYaRegistrado):
        _registrar(colonia, correo="ANA@correo.com")
    assert Cuenta.objects.count() == 1


def test_la_contrasena_no_se_guarda_legible(colonia):
    cuenta = _registrar(colonia)
    assert cuenta.password != CONTRASENA
    assert cuenta.check_password(CONTRASENA)


# --- Vistas -----------------------------------------------------------------------------------


def test_el_formulario_se_muestra_con_enlace_al_aviso(client, colonia):
    respuesta = client.get(reverse("cuentas:registro"))
    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert reverse("cuentas:aviso_privacidad") in contenido
    assert "Centro" in contenido


def test_el_aviso_de_privacidad_es_publico(client):
    assert client.get(reverse("cuentas:aviso_privacidad")).status_code == 200


def test_registro_correcto_redirige_y_crea_la_cuenta(client, colonia):
    respuesta = client.post(reverse("cuentas:registro"), _datos_formulario(colonia))
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("cuentas:registro_exitoso")
    assert Cuenta.objects.get().estado == Estado.POR_VALIDAR


def test_sin_aceptar_el_aviso_la_vista_no_crea_cuenta(client, colonia):
    datos = _datos_formulario(colonia)
    del datos["acepta_aviso_privacidad"]
    respuesta = client.post(reverse("cuentas:registro"), datos)
    assert respuesta.status_code == 200
    assert "Debes aceptar el aviso de privacidad" in respuesta.content.decode()
    assert Cuenta.objects.count() == 0


def test_el_registro_ignora_un_rol_enviado_a_mano(client, colonia):
    datos = _datos_formulario(colonia, rol=Rol.ADMINISTRADOR, estado=Estado.VALIDADA)
    client.post(reverse("cuentas:registro"), datos)
    cuenta = Cuenta.objects.get()
    assert cuenta.rol == Rol.VECINO_SIN_SENSOR
    assert cuenta.estado == Estado.POR_VALIDAR


def test_contrasenas_distintas_se_rechazan(client, colonia):
    datos = _datos_formulario(colonia, confirmar_contrasena="otra-contrasena-2026")
    assert client.post(reverse("cuentas:registro"), datos).status_code == 200
    assert Cuenta.objects.count() == 0


def test_correo_repetido_no_revela_que_existe_ni_crea_otra_cuenta(client, colonia):
    client.post(reverse("cuentas:registro"), _datos_formulario(colonia))
    respuesta = client.post(reverse("cuentas:registro"), _datos_formulario(colonia))
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("cuentas:registro_exitoso")
    assert "Ya existe" not in respuesta.content.decode()
    assert Cuenta.objects.count() == 1


def test_no_se_acepta_una_colonia_inactiva(client, colonia):
    Colonia.objects.filter(pk=colonia.pk).update(activa=False)
    respuesta = client.post(reverse("cuentas:registro"), _datos_formulario(colonia))
    assert respuesta.status_code == 200
    assert Cuenta.objects.count() == 0
