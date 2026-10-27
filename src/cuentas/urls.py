from django.urls import path

from cuentas import views

app_name = "cuentas"

urlpatterns = [
    path("entrar/", views.entrar, name="entrar"),
    path("salir/", views.salir, name="salir"),
    path("inicio/", views.inicio, name="inicio"),
    path("registro/", views.registro, name="registro"),
    path("registro/listo/", views.registro_exitoso, name="registro_exitoso"),
    path("aviso-de-privacidad/", views.aviso_privacidad, name="aviso_privacidad"),
]
