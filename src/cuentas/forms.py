from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from sensores.models import Colonia


class AccesoForm(forms.Form):
    correo = forms.CharField(
        label="Correo electrónico",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    contrasena = forms.CharField(
        label="Contraseña",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class RegistroForm(forms.Form):
    """Registro de un vecino. No pide datos de salud ni deja elegir un rol."""

    nombre = forms.CharField(
        label="Nombre completo",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name", "autofocus": True}),
    )
    correo = forms.EmailField(
        label="Correo electrónico",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    colonia = forms.ModelChoiceField(
        label="Colonia donde vives",
        queryset=Colonia.objects.none(),
        empty_label="Elige tu colonia",
    )
    contrasena = forms.CharField(
        label="Contraseña",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Mínimo 8 caracteres.",
    )
    confirmar_contrasena = forms.CharField(
        label="Confirma tu contraseña",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    acepta_aviso_privacidad = forms.BooleanField(
        required=True,
        error_messages={
            "required": "Debes aceptar el aviso de privacidad para crear tu cuenta.",
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Catálogo cerrado: solo colonias activas.
        self.fields["colonia"].queryset = Colonia.objects.filter(activa=True)

    def clean_correo(self):
        return self.cleaned_data["correo"].strip().lower()

    def clean(self):
        datos = super().clean()
        contrasena = datos.get("contrasena")
        confirmar = datos.get("confirmar_contrasena")
        if contrasena and confirmar and contrasena != confirmar:
            self.add_error("confirmar_contrasena", "Las contraseñas no coinciden.")
        elif contrasena:
            try:
                validate_password(contrasena)
            except ValidationError as error:
                self.add_error("contrasena", error)
        return datos
