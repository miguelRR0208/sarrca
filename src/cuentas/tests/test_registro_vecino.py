"""Pruebas unitarias del registro de vecino · T-189 · HU-001 · RF-01.1/RF-01.2.

ESQUELETO: los nombres marcados con «ADAPTAR» son suposiciones. Antes de correrlo,
abre en el repo el código de T-188 (forms.py / services.py / models.py de cuentas)
y pon los nombres reales. No uses métodos que no existan (p. ej. create_user):
eso fue lo que rompió tests/unitarias/test_inicio_sesion.py.

Ubicación sugerida: src/cuentas/tests/test_registro_vecino.py (junto a las pruebas
de cuentas que ya pasan; no en tests/unitarias).
Comando: pytest src/cuentas/tests/test_registro_vecino.py -v
"""
import pytest

# ADAPTAR: rutas y nombres reales del proyecto
from cuentas.forms import RegistroVecinoForm
from cuentas.models import Cuenta
from sensores.models import Colonia

pytestmark = pytest.mark.django_db


@pytest.fixture
def colonia():
    # ADAPTAR: campos reales de Colonia (catálogo cerrado, D-80 / HU-082)
    return Colonia.objects.create(nombre="Gardenias", municipio="Guadalupe")


@pytest.fixture
def datos(colonia):
    return {
        "nombre": "María Pérez",
        "correo": "maria@example.com",
        "contrasena": "Clave-segura-123",  # ADAPTAR: nombre del campo
        "colonia": colonia.pk,
        "acepta_aviso": True,               # ADAPTAR
    }


def registrar(datos):
    form = RegistroVecinoForm(datos)
    return form, (form.save() if form.is_valid() else None)


# ---- HU-001, criterio 1: datos obligatorios y cuenta creada ----------------
def test_registro_valido_crea_la_cuenta(datos):
    """HU-001 c1: con nombre, correo, contraseña y colonia se crea la cuenta."""
    form, cuenta = registrar(datos)
    assert form.is_valid(), form.errors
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


@pytest.mark.parametrize("contrasena, valida", [("1234567", False), ("12345678", True)])
def test_contrasena_minimo_8_caracteres(datos, contrasena, valida):
    """Ficha RF-01: contraseña de ≥ 8 (frontera 7 / 8)."""
    datos["contrasena"] = contrasena
    form, _ = registrar(datos)
    assert form.is_valid() is valida


def test_la_contrasena_no_se_guarda_legible(datos):
    """RNF-04 / RL-12: nunca en texto legible."""
    _, cuenta = registrar(datos)
    assert cuenta.password != datos["contrasena"]  # ADAPTAR: campo real


# ---- HU-001, criterio 2: aviso de privacidad -------------------------------
def test_sin_aceptar_el_aviso_no_se_crea_la_cuenta(datos):
    """HU-001 c2: sin marcar el aviso no se crea la cuenta."""
    datos["acepta_aviso"] = False
    form, _ = registrar(datos)
    assert not form.is_valid()
    assert Cuenta.objects.count() == 0


def test_se_guarda_fecha_y_version_del_aviso_aceptado(datos):
    """SRS 3.6.1 (Cuenta): fecha y versión del aviso aceptado."""
    _, cuenta = registrar(datos)
    assert cuenta.aviso_aceptado_en is not None      # ADAPTAR
    assert cuenta.aviso_version                      # ADAPTAR


# ---- HU-001, criterios 3 y 4: sin datos de salud; rol y estado --------------
def test_el_formulario_no_pide_datos_de_salud_ni_rol():
    """HU-001 c3 y c4: ningún campo de salud ni selector de rol."""
    campos = set(RegistroVecinoForm().fields)
    assert not {"rol", "estado", "salud", "padecimientos"} & campos


def test_nace_vecino_sin_sensor_por_validar(datos):
    """HU-001 c4: rol Vecino sin sensor y cuenta por validar."""
    _, cuenta = registrar(datos)
    assert cuenta.rol == "VECINO_SIN_SENSOR"         # ADAPTAR
    assert cuenta.estado == "POR_VALIDAR"            # ADAPTAR


def test_no_se_puede_forzar_otro_rol_desde_el_formulario(datos):
    """HU-001 c4 / PE-01: mandar rol=ADMINISTRADOR en el POST no cambia el rol."""
    datos["rol"] = "ADMINISTRADOR"
    _, cuenta = registrar(datos)
    assert cuenta.rol == "VECINO_SIN_SENSOR"         # ADAPTAR


# ---- Ficha RF-01 (no es criterio de HU-001): correo repetido ---------------
def test_correo_repetido_no_crea_otra_cuenta(datos):
    """Ficha RF-01 / IU-12: no se crea otra cuenta y no se revela que existe."""
    registrar(datos)
    registrar(datos)  # mismo correo
    assert Cuenta.objects.filter(correo="maria@example.com").count() == 1
