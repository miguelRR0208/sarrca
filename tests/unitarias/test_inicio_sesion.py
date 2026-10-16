"""Pruebas unitarias del inicio y cierre de sesión (HU-003, RF-02, D-88, T-092).

Origen de cada prueba:
  - HU-003, criterios 1 a 4 (Criterios de aceptación para HU v2.0).
  - RF-02 / D-88: mensaje único, pausa de 15 min tras 5 fallos en 15 min
    (por cuenta y por IP), cierre a las 2 h de inactividad.
  - T-092, rutas 1 (GET/POST /cuentas/entrar/), 2 (POST /cuentas/salir/) y
    la regla común de permisos (403 para un rol ajeno, ADR-017).

Requisitos de prueba: pytest, pytest-django y freezegun (agregar a
requirements.txt si aún no están).

AJUSTAR SI NO COINCIDE CON EL CÓDIGO DE T-109: las constantes y la función
``crear_cuenta`` de abajo concentran todo lo que se supuso (nombres de campos,
valores de rol y estado, ruta de inicio del vecino). Cambiarlas ahí basta; las
pruebas no repiten esos nombres.
"""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from freezegun import freeze_time

pytestmark = pytest.mark.django_db

# --- Supuestos concentrados (ajustar aquí) ---------------------------------
URL_ENTRAR = "/cuentas/entrar/"
URL_SALIR = "/cuentas/salir/"
URL_PANEL = "/"  # ruta 3: pantalla inicial de la Administradora (HU-079)
URL_INICIO_VECINO = "/inicio/"  # «página de inicio» del vecino (sin funciones en el MVP)

MENSAJE_GENERICO = "Correo o contraseña incorrectos"
CONTRASENA = "Clave-segura-123"

ROL_ADMINISTRADOR = "ADMINISTRADOR"
ROL_VECINO_CON_SENSOR = "VECINO_CON_SENSOR"

ESTADO_ACTIVA = "ACTIVA"
ESTADOS_QUE_NO_ENTRAN = ["POR_ACTIVAR", "BAJA", "BLOQUEADA", "SUPRIMIDA"]

MAX_FALLOS = 5
VENTANA_FALLOS = timedelta(minutes=15)
PAUSA = timedelta(minutes=15)
INACTIVIDAD_MAXIMA = timedelta(hours=2)


def crear_cuenta(correo, rol=ROL_ADMINISTRADOR, estado=ESTADO_ACTIVA, contrasena=CONTRASENA):
    """Crea una cuenta con el modelo de usuario del proyecto (autenticación nativa de Django)."""
    modelo = get_user_model()
    return modelo.objects.create_user(
        correo=correo, password=contrasena, rol=rol, estado=estado
    )


# --- Utilidades ------------------------------------------------------------
def intentar_entrar(client, correo, contrasena, ip="10.0.0.1"):
    return client.post(
        URL_ENTRAR,
        {"correo": correo, "contrasena": contrasena},
        REMOTE_ADDR=ip,
    )


def hay_sesion(client):
    return "_auth_user_id" in client.session


def contenido(respuesta):
    return respuesta.content.decode("utf-8")


@pytest.fixture
def administradora():
    return crear_cuenta("doctora@ejemplo.mx", ROL_ADMINISTRADOR)


@pytest.fixture
def vecino():
    return crear_cuenta("vecino@ejemplo.mx", ROL_VECINO_CON_SENSOR)


# =============================================================================
# Ruta 1 GET: formulario
# =============================================================================
class TestFormularioDeEntrada:
    def test_get_muestra_el_formulario(self, client):
        respuesta = client.get(URL_ENTRAR)

        assert respuesta.status_code == 200
        html = contenido(respuesta)
        assert 'name="correo"' in html
        assert 'name="contrasena"' in html

    def test_el_formulario_lleva_token_csrf(self, client):
        respuesta = client.get(URL_ENTRAR)

        assert "csrfmiddlewaretoken" in contenido(respuesta)

    def test_post_sin_token_csrf_es_rechazado(self, administradora):
        from django.test import Client

        cliente_estricto = Client(enforce_csrf_checks=True)

        respuesta = cliente_estricto.post(
            URL_ENTRAR, {"correo": administradora.correo, "contrasena": CONTRASENA}
        )

        assert respuesta.status_code == 403


# =============================================================================
# HU-003, criterio 1: éxito, acceso según rol
# =============================================================================
class TestEntradaCorrecta:
    def test_la_administradora_entra_y_va_al_panel_de_la_red(self, client, administradora):
        respuesta = intentar_entrar(client, administradora.correo, CONTRASENA)

        assert respuesta.status_code == 302
        assert respuesta.url == URL_PANEL
        assert hay_sesion(client)

    def test_un_vecino_entra_y_va_a_la_pagina_de_inicio(self, client, vecino):
        respuesta = intentar_entrar(client, vecino.correo, CONTRASENA)

        assert respuesta.status_code == 302
        assert respuesta.url == URL_INICIO_VECINO
        assert hay_sesion(client)

    def test_la_sesion_pertenece_a_la_cuenta_que_entro(self, client, administradora):
        intentar_entrar(client, administradora.correo, CONTRASENA)

        assert client.session["_auth_user_id"] == str(administradora.pk)

    def test_el_vecino_no_ve_las_funciones_de_la_administradora(self, client, vecino):
        intentar_entrar(client, vecino.correo, CONTRASENA)

        respuesta = client.get(URL_PANEL)

        assert respuesta.status_code == 403

    def test_sin_sesion_el_panel_manda_a_iniciar_sesion(self, client):
        respuesta = client.get(URL_PANEL)

        assert respuesta.status_code == 302
        assert URL_ENTRAR in respuesta.url


# =============================================================================
# HU-003, criterio 2: datos incorrectos sin revelar si el correo existe
# =============================================================================
class TestDatosIncorrectos:
    def test_contrasena_incorrecta_no_entra_y_muestra_el_mensaje_generico(
        self, client, administradora
    ):
        respuesta = intentar_entrar(client, administradora.correo, "otra-contrasena-1")

        assert respuesta.status_code == 200
        assert MENSAJE_GENERICO in contenido(respuesta)
        assert not hay_sesion(client)

    def test_correo_inexistente_no_entra_y_muestra_el_mismo_mensaje(self, client):
        respuesta = intentar_entrar(client, "nadie@ejemplo.mx", CONTRASENA)

        assert respuesta.status_code == 200
        assert MENSAJE_GENERICO in contenido(respuesta)
        assert not hay_sesion(client)

    def test_correo_existente_y_correo_inexistente_dan_la_misma_respuesta(
        self, client, administradora
    ):
        con_correo_real = intentar_entrar(client, administradora.correo, "incorrecta-123")
        con_correo_falso = intentar_entrar(client, "nadie@ejemplo.mx", "incorrecta-123")

        assert con_correo_real.status_code == con_correo_falso.status_code
        assert MENSAJE_GENERICO in contenido(con_correo_real)
        assert MENSAJE_GENERICO in contenido(con_correo_falso)
        # No debe filtrarse ninguna frase distinta que delate la existencia de la cuenta.
        for frase in ("no existe", "no está registrado", "contraseña incorrecta."):
            assert frase not in contenido(con_correo_falso).lower()
            assert frase not in contenido(con_correo_real).lower()

    @pytest.mark.parametrize("correo, contrasena", [("", ""), ("", CONTRASENA), ("a@b.mx", "")])
    def test_campos_vacios_no_entran(self, client, correo, contrasena):
        respuesta = intentar_entrar(client, correo, contrasena)

        assert respuesta.status_code in (200, 400)
        assert not hay_sesion(client)

    def test_el_formulario_no_devuelve_la_contrasena_escrita(self, client, administradora):
        respuesta = intentar_entrar(client, administradora.correo, "secreta-no-mostrar-1")

        assert "secreta-no-mostrar-1" not in contenido(respuesta)


# =============================================================================
# HU-003, criterio 3: cuenta por activar, dada de baja, bloqueada o suprimida
# =============================================================================
class TestCuentasQueNoPuedenEntrar:
    @pytest.mark.parametrize("estado", ESTADOS_QUE_NO_ENTRAN)
    def test_rechaza_el_acceso_aunque_la_contrasena_sea_correcta(self, client, estado):
        cuenta = crear_cuenta("sin.acceso@ejemplo.mx", ROL_VECINO_CON_SENSOR, estado=estado)

        respuesta = intentar_entrar(client, cuenta.correo, CONTRASENA)

        assert respuesta.status_code == 200
        assert not hay_sesion(client)

    @pytest.mark.parametrize("estado", ESTADOS_QUE_NO_ENTRAN)
    def test_el_mensaje_es_el_mismo_que_con_contrasena_mala(self, client, estado):
        """Para no revelar el estado de la cuenta (RF-02, D-88)."""
        cuenta = crear_cuenta("sin.acceso@ejemplo.mx", ROL_VECINO_CON_SENSOR, estado=estado)

        respuesta = intentar_entrar(client, cuenta.correo, CONTRASENA)

        assert MENSAJE_GENERICO in contenido(respuesta)

    def test_el_100_por_ciento_de_los_intentos_es_rechazado(self, client):
        """Criterio 3: «en el 100 % de los intentos»; se prueba con varias cuentas y estados."""
        for numero, estado in enumerate(ESTADOS_QUE_NO_ENTRAN):
            crear_cuenta(f"cuenta{numero}@ejemplo.mx", ROL_VECINO_CON_SENSOR, estado=estado)

        for numero in range(len(ESTADOS_QUE_NO_ENTRAN)):
            intentar_entrar(client, f"cuenta{numero}@ejemplo.mx", CONTRASENA, ip=f"10.0.1.{numero}")
            assert not hay_sesion(client)


# =============================================================================
# HU-003, criterio 4: cuenta de Administrador al instalar (RT-010)
# =============================================================================
class TestAdministradorAlInstalar:
    def test_la_cuenta_creada_por_crear_admin_puede_entrar_de_inmediato(self, client):
        correo = "admin.instalacion@ejemplo.mx"
        try:
            # AJUSTAR los argumentos al comando real de RT-010 / T-097.
            call_command("crear_admin", correo=correo, contrasena=CONTRASENA)
        except CommandError as error:
            if "Unknown command" in str(error):
                pytest.skip("El comando crear_admin (RT-010) aún no existe.")
            raise

        respuesta = intentar_entrar(client, correo, CONTRASENA)

        assert respuesta.status_code == 302
        assert respuesta.url == URL_PANEL
        assert hay_sesion(client)


# =============================================================================
# RF-02 / D-88: 5 fallos en 15 min -> pausa de 15 min (por cuenta y por IP)
# =============================================================================
class TestPausaPorIntentosFallidos:
    def test_la_cuenta_se_pausa_tras_cinco_fallos_aunque_el_sexto_intento_sea_correcto(
        self, client, administradora
    ):
        with freeze_time("2026-10-15 10:00:00"):
            for _ in range(MAX_FALLOS):
                intentar_entrar(client, administradora.correo, "mala-contrasena-1")

            respuesta = intentar_entrar(client, administradora.correo, CONTRASENA)

            assert respuesta.status_code == 200
            assert not hay_sesion(client)

    def test_con_cuatro_fallos_todavia_puede_entrar(self, client, administradora):
        with freeze_time("2026-10-15 10:00:00"):
            for _ in range(MAX_FALLOS - 1):
                intentar_entrar(client, administradora.correo, "mala-contrasena-1")

            respuesta = intentar_entrar(client, administradora.correo, CONTRASENA)

            assert respuesta.status_code == 302
            assert hay_sesion(client)

    def test_la_pausa_termina_a_los_quince_minutos(self, client, administradora):
        with freeze_time("2026-10-15 10:00:00") as reloj:
            for _ in range(MAX_FALLOS):
                intentar_entrar(client, administradora.correo, "mala-contrasena-1")

            reloj.tick(PAUSA + timedelta(seconds=1))
            respuesta = intentar_entrar(client, administradora.correo, CONTRASENA)

            assert respuesta.status_code == 302
            assert hay_sesion(client)

    def test_durante_la_pausa_el_mensaje_no_delata_que_la_cuenta_existe(
        self, client, administradora
    ):
        with freeze_time("2026-10-15 10:00:00"):
            for _ in range(MAX_FALLOS):
                intentar_entrar(client, administradora.correo, "mala-contrasena-1")
                intentar_entrar(client, "nadie@ejemplo.mx", "mala-contrasena-1", ip="10.0.9.9")

            pausada = intentar_entrar(client, administradora.correo, CONTRASENA)
            inexistente = intentar_entrar(client, "nadie@ejemplo.mx", CONTRASENA, ip="10.0.9.9")

            assert pausada.status_code == inexistente.status_code
            assert contenido(pausada) == contenido(inexistente) or (
                MENSAJE_GENERICO in contenido(pausada)
                and MENSAJE_GENERICO in contenido(inexistente)
            )

    def test_fallos_separados_por_mas_de_quince_minutos_no_se_acumulan(
        self, client, administradora
    ):
        with freeze_time("2026-10-15 10:00:00") as reloj:
            for _ in range(MAX_FALLOS - 1):
                intentar_entrar(client, administradora.correo, "mala-contrasena-1")

            reloj.tick(VENTANA_FALLOS + timedelta(seconds=1))
            intentar_entrar(client, administradora.correo, "mala-contrasena-1")
            respuesta = intentar_entrar(client, administradora.correo, CONTRASENA)

            assert respuesta.status_code == 302
            assert hay_sesion(client)

    def test_la_pausa_por_cuenta_no_afecta_a_otra_cuenta_desde_otra_ip(
        self, client, administradora, vecino
    ):
        with freeze_time("2026-10-15 10:00:00"):
            for _ in range(MAX_FALLOS):
                intentar_entrar(client, administradora.correo, "mala-contrasena-1", ip="10.0.0.1")

            respuesta = intentar_entrar(client, vecino.correo, CONTRASENA, ip="10.0.0.2")

            assert respuesta.status_code == 302
            assert hay_sesion(client)

    def test_la_pausa_por_ip_aplica_aunque_se_cambie_de_correo(self, client, vecino):
        with freeze_time("2026-10-15 10:00:00"):
            for numero in range(MAX_FALLOS):
                intentar_entrar(
                    client, f"inexistente{numero}@ejemplo.mx", "mala-contrasena-1", ip="10.0.0.7"
                )

            respuesta = intentar_entrar(client, vecino.correo, CONTRASENA, ip="10.0.0.7")

            assert respuesta.status_code == 200
            assert not hay_sesion(client)

    def test_los_fallos_se_cuentan_por_cuenta_aunque_cambie_la_ip(self, client, administradora):
        with freeze_time("2026-10-15 10:00:00"):
            for numero in range(MAX_FALLOS):
                intentar_entrar(
                    client, administradora.correo, "mala-contrasena-1", ip=f"10.0.2.{numero}"
                )

            respuesta = intentar_entrar(client, administradora.correo, CONTRASENA, ip="10.0.2.99")

            assert respuesta.status_code == 200
            assert not hay_sesion(client)


# =============================================================================
# Ruta 2: cierre de sesión
# =============================================================================
class TestCierreDeSesion:
    def test_post_cierra_la_sesion_y_redirige_al_inicio_de_sesion(self, client, administradora):
        intentar_entrar(client, administradora.correo, CONTRASENA)

        respuesta = client.post(URL_SALIR)

        assert respuesta.status_code == 302
        assert URL_ENTRAR in respuesta.url
        assert not hay_sesion(client)

    def test_despues_de_salir_el_panel_ya_no_es_accesible(self, client, administradora):
        intentar_entrar(client, administradora.correo, CONTRASENA)
        client.post(URL_SALIR)

        respuesta = client.get(URL_PANEL)

        assert respuesta.status_code == 302
        assert URL_ENTRAR in respuesta.url

    def test_salir_solo_acepta_post(self, client, administradora):
        intentar_entrar(client, administradora.correo, CONTRASENA)

        respuesta = client.get(URL_SALIR)

        assert respuesta.status_code == 405
        assert hay_sesion(client)

    def test_salir_sin_token_csrf_es_rechazado(self, administradora):
        from django.test import Client

        cliente_estricto = Client(enforce_csrf_checks=True)
        cliente_estricto.force_login(administradora)

        respuesta = cliente_estricto.post(URL_SALIR)

        assert respuesta.status_code == 403

    def test_salir_sin_sesion_no_falla(self, client):
        respuesta = client.post(URL_SALIR)

        assert respuesta.status_code == 302


# =============================================================================
# RF-02 / D-88: cierre automático a las 2 h de inactividad
# =============================================================================
class TestInactividad:
    def test_la_sesion_se_cierra_tras_dos_horas_sin_actividad(self, client, administradora):
        with freeze_time("2026-10-15 10:00:00") as reloj:
            intentar_entrar(client, administradora.correo, CONTRASENA)

            reloj.tick(INACTIVIDAD_MAXIMA + timedelta(minutes=1))
            respuesta = client.get(URL_PANEL)

            assert respuesta.status_code == 302
            assert URL_ENTRAR in respuesta.url

    def test_la_sesion_sigue_viva_antes_de_las_dos_horas(self, client, administradora):
        with freeze_time("2026-10-15 10:00:00") as reloj:
            intentar_entrar(client, administradora.correo, CONTRASENA)

            reloj.tick(INACTIVIDAD_MAXIMA - timedelta(minutes=1))
            respuesta = client.get(URL_PANEL)

            assert respuesta.status_code == 200

    def test_cada_actividad_reinicia_el_plazo(self, client, administradora):
        with freeze_time("2026-10-15 10:00:00") as reloj:
            intentar_entrar(client, administradora.correo, CONTRASENA)

            reloj.tick(timedelta(hours=1, minutes=30))
            client.get(URL_PANEL)  # actividad: reinicia las 2 h
            reloj.tick(timedelta(hours=1, minutes=30))  # 3 h desde el inicio, 1 h 30 desde la actividad
            respuesta = client.get(URL_PANEL)

            assert respuesta.status_code == 200
