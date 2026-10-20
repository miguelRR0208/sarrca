"""Estado de la red de sensores para el panel del Administrador.

Todo se calcula al leer, con las lecturas y los valores ya guardados: el panel no depende de que
el proceso de fondo esté corriendo para decir qué sensor dejó de transmitir.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from django.db.models import Count, Max
from django.db.models.functions import TruncDate

from calculo.cola import inicio_de_hora
from calculo.dominio.operacion import fuera_de_operacion, umbral_sin_transmitir
from calculo.models import Periodo, ValorCalculado
from lecturas.models import Lectura
from sensores.models import EstadoSensor, Sensor, Ubicacion

DIAS_DE_CONTINUIDAD = 30
PORCION_TRIMESTRE_VALIDO = 0.75
# Una hora cierra a los 20 minutos de la siguiente; antes de eso su valor es preliminar.
CIERRE_DE_HORA = timedelta(hours=1, minutes=20)


class Estado(StrEnum):
    TRANSMITIENDO = "transmitiendo"
    FUERA_DE_OPERACION = "fuera_de_operacion"
    SIN_LECTURAS = "sin_lecturas"


ETIQUETAS_ESTADO = {
    Estado.TRANSMITIENDO: "Transmitiendo",
    Estado.FUERA_DE_OPERACION: "Fuera de operación",
    Estado.SIN_LECTURAS: "Sin lecturas todavía",
}


class EstadoDia(StrEnum):
    VALIDO = "valido"
    INCOMPLETO = "incompleto"
    SIN_LECTURAS = "sin_lecturas"
    EN_CURSO = "en_curso"


ETIQUETAS_DIA = {
    EstadoDia.VALIDO: "Día válido",
    EstadoDia.INCOMPLETO: "Incompleto",
    EstadoDia.SIN_LECTURAS: "Sin lecturas",
    EstadoDia.EN_CURSO: "Hoy, en curso",
}


@dataclass(frozen=True, slots=True)
class DiaDeContinuidad:
    fecha: date
    estado: EstadoDia

    @property
    def etiqueta(self) -> str:
        return ETIQUETAS_DIA[self.estado]


@dataclass(slots=True)
class EstadoDeSensor:
    """Lo que el panel muestra de un sensor activo. Nunca lleva la MAC, el token ni el apodo."""

    id: int
    nombre: str
    colonia: str | None
    municipio: str | None
    estado: Estado
    ultima_lectura: datetime | None
    ultima_pm25: float | None
    ultima_pm10: float | None
    sin_lectura_desde: timedelta | None
    umbral: timedelta
    hora_cerrada: datetime
    pm25: Decimal | None  # None = «datos insuficientes»
    pm10: Decimal | None
    continuidad: list[DiaDeContinuidad] = field(default_factory=list)

    @property
    def etiqueta_estado(self) -> str:
        return ETIQUETAS_ESTADO[self.estado]

    @property
    def dias_contados(self) -> int:
        return sum(1 for dia in self.continuidad if dia.estado != EstadoDia.EN_CURSO)

    @property
    def dias_validos(self) -> int:
        return sum(1 for dia in self.continuidad if dia.estado == EstadoDia.VALIDO)

    @property
    def porcentaje_validos(self) -> int | None:
        if not self.dias_contados:
            return None
        return round(100 * self.dias_validos / self.dias_contados)


@dataclass(slots=True)
class EstadoDeLaRed:
    ahora: datetime
    sensores: list[EstadoDeSensor]

    def con_estado(self, estado: Estado) -> list[EstadoDeSensor]:
        return [sensor for sensor in self.sensores if sensor.estado == estado]

    @property
    def transmitiendo(self) -> list[EstadoDeSensor]:
        return self.con_estado(Estado.TRANSMITIENDO)

    @property
    def fuera_de_operacion(self) -> list[EstadoDeSensor]:
        return self.con_estado(Estado.FUERA_DE_OPERACION)


@dataclass(frozen=True, slots=True)
class TrimestreEnCurso:
    """Días válidos de un sensor en el trimestre de calendario en curso.

    El trimestre es válido con el 75 % de sus días de calendario válidos, operara o no el sensor.
    Aquí se cuentan solo los días ya terminados; hoy no entra.
    """

    inicio: date
    fin: date
    dias_validos: int
    dias_transcurridos: int

    @property
    def dias_del_trimestre(self) -> int:
        return (self.fin - self.inicio).days + 1

    @property
    def minimo(self) -> int:
        return math.ceil(PORCION_TRIMESTRE_VALIDO * self.dias_del_trimestre)

    @property
    def porcentaje(self) -> int | None:
        if not self.dias_transcurridos:
            return None
        # Con los 5 hacia arriba, como el resto de las cifras que se informan.
        return math.floor(100 * self.dias_validos / self.dias_transcurridos + 0.5)

    @property
    def alcanza(self) -> bool:
        return self.porcentaje is not None and self.porcentaje >= 100 * PORCION_TRIMESTRE_VALIDO


def limites_del_trimestre(dia: date) -> tuple[date, date]:
    primer_mes = 3 * ((dia.month - 1) // 3) + 1
    inicio = date(dia.year, primer_mes, 1)
    if primer_mes == 10:
        siguiente = date(dia.year + 1, 1, 1)
    else:
        siguiente = date(dia.year, primer_mes + 3, 1)
    return inicio, siguiente - timedelta(days=1)


def trimestre_en_curso(sensor_id: int, hoy: date) -> TrimestreEnCurso:
    """Los días válidos de PM2.5 del trimestre en curso, del primer día a ayer."""
    inicio, fin = limites_del_trimestre(hoy)
    validos = ValorCalculado.objects.filter(
        sensor_id=sensor_id,
        periodo=Periodo.DIA,
        variable="pm25",
        es_valido=True,
        inicio__gte=datetime.combine(inicio, datetime.min.time()),
        inicio__lt=datetime.combine(hoy, datetime.min.time()),
    ).count()
    return TrimestreEnCurso(inicio, fin, validos, (hoy - inicio).days)


def ultima_hora_cerrada(ahora: datetime) -> datetime:
    """La hora más reciente que ya cerró: a las 16:11 es la de las 14:00 (cerró a las 15:20)."""
    return inicio_de_hora(ahora - CIERRE_DE_HORA)


def _colonias_vigentes(ids: list[int]) -> dict[int, tuple[str, str]]:
    ubicaciones = Ubicacion.objects.filter(
        sensor_id__in=ids, vigente_hasta__isnull=True
    ).select_related("colonia")
    return {u.sensor_id: (u.colonia.nombre, u.colonia.municipio) for u in ubicaciones}


def _ultimas_lecturas(ids: list[int]) -> dict[int, Lectura]:
    ultimas = (
        Lectura.objects.filter(sensor_id__in=ids).values("sensor_id").annotate(hora=Max("hora"))
    )
    filas = Lectura.objects.filter(
        sensor_id__in=ids, hora__in=[fila["hora"] for fila in ultimas]
    ).only("sensor_id", "hora", "intervalo_s", "pm2_5", "pm10_0")
    por_sensor: dict[int, Lectura] = {}
    for lectura in sorted(filas, key=lambda lectura: (lectura.hora, lectura.pk)):
        por_sensor[lectura.sensor_id] = lectura
    return por_sensor


def _particulas_de_la_hora(ids: list[int], hora: datetime) -> dict[tuple[int, str], Decimal]:
    filas = ValorCalculado.objects.filter(
        sensor_id__in=ids,
        periodo=Periodo.HORA,
        inicio=hora,
        variable__in=["pm25", "pm10"],
        es_valido=True,
    ).values_list("sensor_id", "variable", "valor")
    return {(sensor_id, variable): valor for sensor_id, variable, valor in filas}


def continuidad(
    ids: list[int], hoy: date, desde_por_sensor: dict[int, date], dias: int = DIAS_DE_CONTINUIDAD
) -> dict[int, list[DiaDeContinuidad]]:
    """El estado de cada uno de los últimos `dias` días de cada sensor, del más antiguo a hoy.

    Un día es válido si su promedio de 24 h de PM2.5 lo es (18 horas válidas o más); incompleto
    si tuvo lecturas pero no alcanzó; hoy siempre está en curso. Los días anteriores a la fecha
    desde la que el sensor recibe lecturas no se muestran.
    """
    inicio = hoy - timedelta(days=dias - 1)
    desde = datetime.combine(inicio, datetime.min.time())
    con_lecturas: dict[int, set[date]] = defaultdict(set)
    for fila in (
        Lectura.objects.filter(sensor_id__in=ids, hora__gte=desde)
        .annotate(dia=TruncDate("hora"))
        .values("sensor_id", "dia")
        .annotate(n=Count("id"))
    ):
        con_lecturas[fila["sensor_id"]].add(fila["dia"])
    validos: dict[int, set[date]] = defaultdict(set)
    for sensor_id, inicio_dia in ValorCalculado.objects.filter(
        sensor_id__in=ids,
        periodo=Periodo.DIA,
        variable="pm25",
        es_valido=True,
        inicio__gte=desde,
    ).values_list("sensor_id", "inicio"):
        validos[sensor_id].add(inicio_dia.date())

    resultado = {}
    for sensor_id in ids:
        primero = max(inicio, desde_por_sensor.get(sensor_id, inicio))
        dias_sensor = []
        fecha = primero
        while fecha <= hoy:
            if fecha == hoy:
                estado = EstadoDia.EN_CURSO
            elif fecha in validos[sensor_id]:
                estado = EstadoDia.VALIDO
            elif fecha in con_lecturas[sensor_id]:
                estado = EstadoDia.INCOMPLETO
            else:
                estado = EstadoDia.SIN_LECTURAS
            dias_sensor.append(DiaDeContinuidad(fecha, estado))
            fecha += timedelta(days=1)
        resultado[sensor_id] = dias_sensor
    return resultado


def _orden(sensor: EstadoDeSensor):
    """Primero los fuera de operación, del que lleva más tiempo al que lleva menos; luego los que
    transmiten y al final los que no tienen lecturas, cada grupo por nombre."""
    if sensor.estado == Estado.FUERA_DE_OPERACION:
        return (0, -sensor.sin_lectura_desde.total_seconds(), sensor.nombre.lower())
    if sensor.estado == Estado.TRANSMITIENDO:
        return (1, 0, sensor.nombre.lower())
    return (2, 0, sensor.nombre.lower())


def estado_red(ahora: datetime) -> EstadoDeLaRed:
    """El estado de cada sensor activo, en el orden del panel. Los dados de baja no aparecen."""
    sensores = list(
        Sensor.objects.filter(estado=EstadoSensor.ACTIVO).only(
            "id", "nombre_corto", "lecturas_desde"
        )
    )
    ids = [sensor.pk for sensor in sensores]
    colonias = _colonias_vigentes(ids)
    ultimas = _ultimas_lecturas(ids)
    hora = ultima_hora_cerrada(ahora)
    particulas = _particulas_de_la_hora(ids, hora)
    dias = continuidad(ids, ahora.date(), {s.pk: s.lecturas_desde for s in sensores})

    estados = []
    for sensor in sensores:
        ultima = ultimas.get(sensor.pk)
        intervalo = ultima.intervalo_s if ultima else None
        if ultima is None:
            estado = Estado.SIN_LECTURAS
        elif fuera_de_operacion(ultima.hora, intervalo, ahora):
            estado = Estado.FUERA_DE_OPERACION
        else:
            estado = Estado.TRANSMITIENDO
        colonia, municipio = colonias.get(sensor.pk, (None, None))
        estados.append(
            EstadoDeSensor(
                id=sensor.pk,
                nombre=sensor.nombre_corto,
                colonia=colonia,
                municipio=municipio,
                estado=estado,
                ultima_lectura=ultima.hora if ultima else None,
                ultima_pm25=ultima.pm2_5 if ultima else None,
                ultima_pm10=ultima.pm10_0 if ultima else None,
                sin_lectura_desde=ahora - ultima.hora if ultima else None,
                umbral=umbral_sin_transmitir(intervalo),
                hora_cerrada=hora,
                pm25=particulas.get((sensor.pk, "pm25")),
                pm10=particulas.get((sensor.pk, "pm10")),
                continuidad=dias[sensor.pk],
            )
        )
    return EstadoDeLaRed(ahora=ahora, sensores=sorted(estados, key=_orden))


def promedio_de_ayer(sensor_id: int, hoy: date) -> dict[str, Decimal | None]:
    """El promedio de 24 h de PM2.5 y PM10 del día anterior; None si el día no fue válido."""
    inicio = datetime.combine(hoy - timedelta(days=1), datetime.min.time())
    valores = dict(
        ValorCalculado.objects.filter(
            sensor_id=sensor_id,
            periodo=Periodo.DIA,
            inicio=inicio,
            variable__in=["pm25", "pm10"],
            es_valido=True,
        ).values_list("variable", "valor")
    )
    return {"pm25": valores.get("pm25"), "pm10": valores.get("pm10")}


def hueco_mas_largo(
    sensor_id: int, ahora: datetime, dias: int = DIAS_DE_CONTINUIDAD
) -> timedelta | None:
    """El tiempo más largo sin transmitir en los últimos `dias` días, contando hasta ahora.

    Solo cuenta lo que pasa del umbral de «sin transmitir»: un envío perdido no es un hueco.
    None si el sensor nunca ha transmitido.
    """
    desde = ahora - timedelta(days=dias)
    horas = list(
        Lectura.objects.filter(sensor_id=sensor_id, hora__gte=desde)
        .order_by("hora")
        .values_list("hora", "intervalo_s")
    )
    anterior = (
        Lectura.objects.filter(sensor_id=sensor_id, hora__lt=desde)
        .order_by("-hora")
        .values_list("hora", "intervalo_s")
        .first()
    )
    if anterior is not None:
        horas.insert(0, (desde, anterior[1]))
    if not horas:
        return None
    mayor = timedelta(0)
    for (hora, intervalo), (siguiente, _) in zip(horas, [*horas[1:], (ahora, None)], strict=True):
        hueco = siguiente - hora
        if hueco > umbral_sin_transmitir(intervalo) and hueco > mayor:
            mayor = hueco
    return mayor


# Calendario del reporte mensual


class EstadoDelDia(StrEnum):
    EXCEDENCIA = "excedencia"
    VALIDO = "valido"
    INCOMPLETO = "incompleto"
    SIN_LECTURAS = "sin_lecturas"
    EN_CURSO = "en_curso"
    POR_VENIR = "por_venir"


ETIQUETAS_DEL_DIA = {
    EstadoDelDia.EXCEDENCIA: "Excedencia",
    EstadoDelDia.VALIDO: "Día válido",
    EstadoDelDia.INCOMPLETO: "Incompleto",
    EstadoDelDia.SIN_LECTURAS: "Sin lecturas",
    EstadoDelDia.EN_CURSO: "Hoy, en curso",
    EstadoDelDia.POR_VENIR: "Por venir",
}


@dataclass(frozen=True, slots=True)
class DiaDelCalendario:
    fecha: date
    estado: EstadoDelDia
    con_lecturas: bool

    @property
    def etiqueta(self) -> str:
        return ETIQUETAS_DEL_DIA[self.estado]


def calendario_del_mes(
    ids: list[int], primer_dia: date, ultimo_dia: date, hoy: date
) -> dict[int, list[DiaDelCalendario]]:
    """Cada día del mes de cada sensor, con el mismo criterio que la continuidad del panel.

    Excedencia si el promedio de 24 h de PM2.5 o de PM10 la tuvo; válido si el día de PM2.5 lo
    fue; incompleto si tuvo lecturas pero no alcanzó. Hoy está en curso y lo que sigue, por venir.
    """
    desde = datetime.combine(primer_dia, datetime.min.time())
    hasta = datetime.combine(ultimo_dia + timedelta(days=1), datetime.min.time())
    con_lecturas: dict[int, set[date]] = defaultdict(set)
    for sensor_id, dia in (
        Lectura.objects.filter(sensor_id__in=ids, hora__gte=desde, hora__lt=hasta)
        .annotate(dia=TruncDate("hora"))
        .values_list("sensor_id", "dia")
        .distinct()
    ):
        con_lecturas[sensor_id].add(dia)
    validos: dict[int, set[date]] = defaultdict(set)
    excedencias: dict[int, set[date]] = defaultdict(set)
    for sensor_id, variable, inicio, valido, excedencia in ValorCalculado.objects.filter(
        sensor_id__in=ids,
        periodo=Periodo.DIA,
        variable__in=["pm25", "pm10"],
        inicio__gte=desde,
        inicio__lt=hasta,
    ).values_list("sensor_id", "variable", "inicio", "es_valido", "excedencia"):
        if valido and variable == "pm25":
            validos[sensor_id].add(inicio.date())
        if excedencia:
            excedencias[sensor_id].add(inicio.date())

    resultado = {}
    for sensor_id in ids:
        dias = []
        fecha = primer_dia
        while fecha <= ultimo_dia:
            if fecha > hoy:
                estado = EstadoDelDia.POR_VENIR
            elif fecha == hoy:
                estado = EstadoDelDia.EN_CURSO
            elif fecha in excedencias[sensor_id]:
                estado = EstadoDelDia.EXCEDENCIA
            elif fecha in validos[sensor_id]:
                estado = EstadoDelDia.VALIDO
            elif fecha in con_lecturas[sensor_id]:
                estado = EstadoDelDia.INCOMPLETO
            else:
                estado = EstadoDelDia.SIN_LECTURAS
            dias.append(DiaDelCalendario(fecha, estado, fecha in con_lecturas[sensor_id]))
            fecha += timedelta(days=1)
        resultado[sensor_id] = dias
    return resultado
