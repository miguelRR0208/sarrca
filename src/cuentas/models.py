"""Provisional: existe solo para que `AUTH_USER_MODEL` apunte a un modelo.

No tiene migración: no corran `makemigrations` sobre este archivo.
"""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models


class Cuenta(AbstractBaseUser):
    correo = models.EmailField(unique=True)

    objects = BaseUserManager()

    USERNAME_FIELD = "correo"
