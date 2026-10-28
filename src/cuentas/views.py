from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from cuentas.forms import AccesoForm, RegistroForm
from cuentas.services import (
    VERSION_AVISO_PRIVACIDAD,
    AvisoPrivacidadNoAceptado,
    CorreoYaRegistrado,
    ResultadoAcceso,
    cerrar_sesion,
    destino_inicial,
    iniciar_sesion,
    registrar_vecino,
)

# El mismo mensaje para un correo que no existe, una contraseña mala y una cuenta que no puede
# entrar: así no se revela qué correos están registrados.
MENSAJE_DATOS_INCORRECTOS = "Correo o contraseña incorrectos."
MENSAJE_PAUSA = (
    f"Demasiados intentos. Espere {settings.SARRCA_PAUSA_ACCESO_MIN} minutos "
    "para volver a intentar."
)


def _siguiente_seguro(request) -> str | None:
    siguiente = request.POST.get("next") or request.GET.get("next")
    if siguiente and url_has_allowed_host_and_scheme(
        siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return siguiente
    return None


@require_http_methods(["GET", "POST"])
def entrar(request):
    if request.user.is_authenticated:
        return redirect(destino_inicial(request.user))

    mensaje = None
    formulario = AccesoForm(request.POST or None)
    if request.method == "POST" and formulario.is_valid():
        resultado, cuenta = iniciar_sesion(
            request, formulario.cleaned_data["correo"], formulario.cleaned_data["contrasena"]
        )
        if resultado == ResultadoAcceso.ENTRO:
            return redirect(_siguiente_seguro(request) or destino_inicial(cuenta))
        mensaje = (
            MENSAJE_PAUSA if resultado == ResultadoAcceso.PAUSADO else MENSAJE_DATOS_INCORRECTOS
        )
        # La contraseña nunca se devuelve en el formulario.
        formulario = AccesoForm(initial={"correo": formulario.cleaned_data["correo"]})

    estado = 429 if mensaje == MENSAJE_PAUSA else 200
    contexto = {
        "formulario": formulario,
        "mensaje": mensaje,
        "siguiente": request.GET.get("next", ""),
    }
    return render(request, "cuentas/entrar.html", contexto, status=estado)


@require_POST
def salir(request):
    if request.user.is_authenticated:
        cerrar_sesion(request)
    return redirect("cuentas:entrar")


@login_required
def inicio(request):
    """Página inicial de los vecinos. En el MVP todavía no tiene funciones."""
    return render(request, "cuentas/inicio.html")


@require_http_methods(["GET", "POST"])
def registro(request):
    """Registro de un vecino con aceptación del aviso de privacidad. Es una vista pública."""
    if request.user.is_authenticated:
        return redirect(destino_inicial(request.user))

    formulario = RegistroForm(request.POST or None)
    if request.method == "POST" and formulario.is_valid():
        datos = formulario.cleaned_data
        try:
            registrar_vecino(
                nombre=datos["nombre"],
                correo=datos["correo"],
                contrasena=datos["contrasena"],
                colonia=datos["colonia"],
                acepta_aviso_privacidad=datos["acepta_aviso_privacidad"],
            )
        except CorreoYaRegistrado:
            # Misma respuesta que un registro nuevo: no se revela qué correos ya existen
            # (ficha de RF-01, IU-12). Quien ya tiene cuenta puede iniciar sesión desde ahí.
            return redirect("cuentas:registro_exitoso")
        except AvisoPrivacidadNoAceptado:
            formulario.add_error(
                "acepta_aviso_privacidad",
                "Debes aceptar el aviso de privacidad para crear tu cuenta.",
            )
        except ValidationError as error:
            formulario.add_error("contrasena", error)
        else:
            return redirect("cuentas:registro_exitoso")
    return render(request, "cuentas/registro.html", {"formulario": formulario})


@require_http_methods(["GET"])
def registro_exitoso(request):
    """Confirma que la cuenta se creó y que queda pendiente de validación."""
    return render(request, "cuentas/registro_exitoso.html")


@require_http_methods(["GET"])
def aviso_privacidad(request):
    """Aviso de privacidad, consultable en todo momento y sin iniciar sesión."""
    return render(
        request, "cuentas/aviso_privacidad.html", {"version": VERSION_AVISO_PRIVACIDAD}
    )
