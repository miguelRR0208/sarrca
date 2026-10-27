"""Interfaz de la fuente de lecturas.

Todo el sistema habla con `FuenteDeLecturas`; solo los adaptadores de
`recepcion/adapters/` saben cómo responde la nube real (rutas, hora UTC+8,
formatos del campo `value`). Aquí no se importa Django.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

# La forma de la lectura es de `lecturas`; se vuelve a exportar aquí para que los
# adaptadores y la recepción la sigan tomando de la interfaz de la fuente.
from lecturas.tipos import LecturaNormalizada, Origen, Ruta

__all__ = [
    "FuenteDeLecturas",
    "FuenteNoDisponible",
    "LecturaNormalizada",
    "Origen",
    "ResultadoToken",
    "Ruta",
    "SensorConsultado",
]


@dataclass(frozen=True, slots=True)
class SensorConsultado:
    """Lo que un adaptador necesita para consultar un sensor.

    La MAC y el token van descifrados, así que no salen en el repr
    (por si alguien hace print o log del objeto).
    """

    id: int
    mac: str = field(repr=False)
    token: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class ResultadoToken:
    """Respuesta de `obtener_token`, la usa la verificación del alta."""

    token: str = field(repr=False)
    apodo: str | None
    ultima: LecturaNormalizada | None


class FuenteNoDisponible(Exception):
    """La fuente no respondió o respondió con error.

    Solo lleva el motivo y el id del sensor: nunca la URL, la MAC ni el token.
    `respondio` distingue una nube que contestó con error o sin datos (un token
    que cambió, una MAC que no existe) de una que no contestó.
    """

    def __init__(
        self, motivo: str, sensor_id: int | None = None, *, respondio: bool = False
    ) -> None:
        self.motivo = motivo
        self.sensor_id = sensor_id
        self.respondio = respondio
        if sensor_id is None:
            super().__init__(motivo)
        else:
            super().__init__(f"sensor {sensor_id}: {motivo}")


class FuenteDeLecturas(Protocol):
    """Las tres operaciones lanzan `FuenteNoDisponible` si algo sale mal."""

    def historial(
        self, sensor: SensorConsultado, pagina: int, tamano: int
    ) -> list[LecturaNormalizada]:
        """Una página del historial, de la más reciente a la más antigua.

        El sondeo pide la página 1 con 5 lecturas; el historial diario,
        páginas de 50.
        """
        ...

    def ultima_lectura(self, sensor: SensorConsultado) -> LecturaNormalizada: ...

    def obtener_token(self, mac: str) -> ResultadoToken: ...
