"""Pruebas unitarias del registro de vecino · T-189 · HU-001 · RF-01.1/RF-01.2.

Probadas contra el código real de T-188: `RegistroForm` (cuentas/forms.py) valida los datos
y `registrar_vecino` (cuentas/services.py) crea la cuenta.
Comando: pytest src/cuentas/tests/test_registro_vecino.py -v
"""
import pytest

from cuentas.forms import RegistroForm
from cuentas.models import Cuenta, Estado, Origen, Rol
from cuentas.services import VERSION_AVISO_PRIVACIDAD, CorreoYaRegistrado, registrar_vecino
from sensores.models import Colonia

pytestmark = pytest.mark.django_db


@pytest.fixture
def colonia():
    # Catálogo cerrado (D-80 / HU-082)
    return Colonia.objects.create(nombre="Gardenias", municipio="Guadalupe")


@pytest.fixture
def datos(colonia):
    return {
        "nombre": "María Pérez",
        "correo": "maria@example.com",
        "contrasena": "Clave-segura-123",
        "confirmar_contrasena": "Clave-segura-123",
        "colonia": colonia.pk,
        "acepta_aviso_privacidad": True,
    }


def registrar(datos):
    """Igual que la vista: valida el formulario y, si pasa, crea la cuenta con el servicio."""
    form = RegistroForm(datos)
    if not form.is_valid():
        return form, None
    limpio = form.cleaned_data
    cuenta = registrar_vecino(
        nombre=limpio["nombre"],
        correo=limpio["correo"],
        contrasena=limpio["contrasena"],
        colonia=limpio["colonia"],
        acepta_aviso_privacidad=limpio["acepta_aviso_privacidad"],
    )
    return form, cuenta


# ---- HU-001, criterio 1: datos obligatorios y cuenta creada ----------------
def test_registro_valido_crea_la_cuenta(datos):
    """HU-001 c1: con nombre, correo, contraseña y colonia se crea la cuenta."""
    form, cuenta = registrar(datos)
    assert form.is_valid(), form.errors
    assert cuenta is not None
    assert Cuenta.objects.filter(correo="maria@example.com").count() == 1


@pytest.mark.parametrize("campo", ["nombre", "correo", "contrasena", "colonia"])
def test_falta_un_dato_obligatorio_no_crea_cuenta(datos, campo):
    """HU-001 c1: cada dato obligatorio faltante rechaza el registro."""
    datos.pop(campo)
    form, _ = registrar(datos)
    assert not form.is_valid()
    assert Cuenta.objects.count() == 0


def test_colonia_fuera_del_catalogo_se_rechaza(datos):
    """HU-001 c1 / RB-13: la colonia se elige del catálogo, no se escribe."""
    datos["colonia"] = 999999
    form, _ = registrar(datos)
    assert not form.is_valid()
    assert Cuenta.objects.count() == 0


@pytest.mark.parametrize(("contrasena", "valida"), [("Tq7mzkp", False), ("Tq7mzkpw", True)])
def test_contrasena_minimo_8_caracteres(datos, contrasena, valida):
    """Ficha RF-01 / D-88: contraseña de ≥ 8 (frontera 7 / 8)."""
    datos["contrasena"] = contrasena
    datos["confirmar_contrasena"] = contrasena
    form, _ = registrar(datos)
    assert form.is_valid() is valida


def test_contrasenas_distintas_se_rechazan(datos):
    """La confirmación debe coincidir con la contraseña."""
    datos["confirmar_contrasena"] = "Otra-clave-456"
    form, _ = registrar(datos)
    assert not form.is_valid()
    assert Cuenta.objects.count() == 0


def test_la_contrasena_no_se_guarda_legible(datos):
    """RNF-04 / RL-12: nunca en texto legible."""
    _, cuenta = registrar(datos)
    assert cuenta.password != datos["contrasena"]
    assert cuenta.check_password(datos["contrasena"])


# ---- HU-001, criterio 2: aviso de privacidad -------------------------------
def test_sin_aceptar_el_aviso_no_se_crea_la_cuenta(datos):
    """HU-001 c2: sin marcar el aviso no se crea la cuenta."""
    datos["acepta_aviso_privacidad"] = False
    form, _ = registrar(datos)
    assert not form.is_valid()
    assert Cuenta.objects.count() == 0


def test_se_guarda_fecha_y_version_del_aviso_aceptado(datos):
    """SRS 3.6.1 (Cuenta): fecha y versión del aviso aceptado."""
    _, cuenta = registrar(datos)
    assert cuenta.aviso_privacidad_aceptado_en is not None
    assert cuenta.aviso_privacidad_version == VERSION_AVISO_PRIVACIDAD


# ---- HU-001, criterios 3 y 4: sin datos de salud; rol y estado --------------
def test_el_formulario_no_pide_datos_de_salud_ni_rol():
    """HU-001 c3 y c4: ningún campo de salud ni selector de rol."""
    campos = set(RegistroForm().fields)
    assert not {"rol", "estado", "salud", "padecimientos"} & campos


def test_nace_vecino_sin_sensor_por_validar_de_registro_propio(datos):
    """HU-001 c4 / D-60: rol Vecino sin sensor, cuenta por validar, registro propio."""
    _, cuenta = registrar(datos)
    assert cuenta.rol == Rol.VECINO_SIN_SENSOR
    assert cuenta.estado == Estado.POR_VALIDAR
    assert cuenta.origen == Origen.REGISTRO_PROPIO


def test_no_se_puede_forzar_otro_rol_desde_el_formulario(datos):
    """HU-001 c4 / PE-01: mandar rol=administrador en el POST no cambia el rol."""
    datos["rol"] = Rol.ADMINISTRADOR
    datos["estado"] = Estado.VALIDADA
    _, cuenta = registrar(datos)
    assert cuenta.rol == Rol.VECINO_SIN_SENSOR
    assert cuenta.estado == Estado.POR_VALIDAR


# ---- Ficha RF-01 (no es criterio de HU-001): correo repetido ---------------
def test_correo_repetido_no_crea_otra_cuenta(datos):
    """Ficha RF-01 / IU-12: no se crea otra cuenta. El servicio lo rechaza y la vista responde
    igual que a un registro nuevo, para no revelar que el correo existe (ver test_registro.py)."""
    registrar(datos)
    with pytest.raises(CorreoYaRegistrado):
        registrar(datos)
    assert Cuenta.objects.filter(correo="maria@example.com").count() == 1
