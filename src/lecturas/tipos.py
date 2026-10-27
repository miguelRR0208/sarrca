"""Forma de una lectura ya interpretada, la que entrega cualquier fuente.

Vive aquí y no en `recepcion` para que `lecturas` no dependa de la recepción:
la recepción produce estas lecturas y `lecturas` las guarda. Aquí no se importa Django.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Ruta(StrEnum):
    """Por dónde llegó la lectura."""

    HISTORIAL = "history"
    ULTIMA = "dataMacByKey"


class Origen(StrEnum):
    NUBE = "nube"
    HISTORICO = "historico"


@dataclass(frozen=True, slots=True)
class LecturaNormalizada:
    """Una lectura ya interpretada, lista para `registrar_lectura`.

    Los valores van tal como llegaron (sin redondear). `None` significa
    «sin dato»; con batería el VOC llega en 0 y el adaptador ya lo pasa a None.
    """

    sensor_id: int  # 0 si el sensor todavía no existe (la última lectura del alta)
    hora_local: datetime  # sin zona, hora de Zacatecas
    hora_nube: str  # tal cual la dio la nube (texto UTC+8 o segundos Unix)
    ruta: Ruta
    crudo: str  # el campo value tal como llegó, sin el token
    intervalo_s: int | None  # sleep_interval; None si no vino
    pm1_0: float | None
    pm2_5: float | None
    pm4_0: float | None
    pm10_0: float | None
    co2: float | None
    temperatura_sen55: float | None
    humedad_sen55: float | None
    temperatura_scd40: float | None
    humedad_scd40: float | None
    voc: float | None
    nox: float | None
    origen: Origen = Origen.NUBE
