"""Contrato de adquisición para futuras interfaces de sensores.

No incluye controlador ni indica que haya sensores conectados. El proveedor
real debe identificarse y validar sus propios datos antes de persistirlos.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from math import isfinite
from typing import Protocol


class ProveedorAdquisicion(Protocol):
    """Interfaz que deberá implementar un adaptador de hardware real."""

    identificador: str

    @property
    def conectado(self) -> bool:
        """Disponibilidad lógica de la fuente; no implica hardware físico."""

    def leer(self) -> "CapturaSensor":
        """Devuelve una captura con unidades y origen validados."""


@dataclass(frozen=True)
class CapturaSensor:
    identificador_sensor: str
    variables: dict
    origen_dato: str = "real"
    unidades: dict = field(default_factory=dict)
    requeridas: tuple = ()
    fecha_hora: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    esquema: dict = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.identificador_sensor, str) or not self.identificador_sensor.strip():
            raise ValueError("Debe identificar el sensor que produjo la captura.")
        if self.origen_dato not in ("real", "simulado"):
            raise ValueError("El origen debe ser real o simulado.")
        if not isinstance(self.variables, dict):
            raise ValueError("Las variables del sensor deben ser un diccionario.")
        if not isinstance(self.esquema, dict) or not isinstance(self.unidades, dict):
            raise ValueError("El esquema y las unidades deben ser diccionarios.")
        if not isinstance(self.requeridas, (tuple, list)) or any(not isinstance(x, str) for x in self.requeridas):
            raise ValueError("Las variables requeridas deben ser nombres de variable.")
        permitidas = {"tension_v", "corriente_a", "corriente_arranque_a", "frecuencia_hz",
                      "factor_potencia", "potencia_activa_kw", "potencia_aparente_kva",
                      "potencia_reactiva_kvar", "energia_kwh"} | set(self.esquema)
        desconocidas = set(self.variables) - permitidas
        if desconocidas:
            raise ValueError(f"Variables de sensor no reconocidas: {', '.join(sorted(desconocidas))}.")
        for campo, valor in self.variables.items():
            if valor is None:
                raise ValueError(f"{campo} está incompleto: el valor es nulo.")
            if isinstance(valor, bool):
                raise ValueError(f"{campo} debe ser numérico.")
            try:
                numero = float(valor)
            except (TypeError, ValueError):
                raise ValueError(f"{campo} debe ser numérico.") from None
            regla = self.esquema.get(campo, {})
            if not isinstance(regla, dict):
                raise ValueError(f"La definición de {campo} debe ser un diccionario.")
            if not isfinite(numero) or (numero < 0 and not regla.get("permitir_negativo", False)):
                raise ValueError(f"{campo} debe ser finito y no negativo salvo que su esquema permita negativos.")
            if campo == "factor_potencia" and not 0 < numero <= 1:
                raise ValueError("El factor de potencia debe estar entre 0 y 1.")
            for limite in ("minimo", "maximo"):
                if limite in regla:
                    umbral = regla[limite]
                    try:
                        umbral = float(umbral)
                    except (TypeError, ValueError):
                        raise ValueError(f"Límite {limite} inválido para {campo}.") from None
                    if isinstance(regla[limite], bool) or not isfinite(umbral):
                        raise ValueError(f"Límite {limite} inválido para {campo}.")
            if "minimo" in regla and numero < float(regla["minimo"]):
                raise ValueError(f"{campo} está por debajo de su límite configurado.")
            if "maximo" in regla and numero > float(regla["maximo"]):
                raise ValueError(f"{campo} supera su límite configurado.")
            unidades_base = {"tension_v": "V", "corriente_a": "A", "corriente_arranque_a": "A",
                             "frecuencia_hz": "Hz", "factor_potencia": "1", "potencia_activa_kw": "kW",
                             "potencia_aparente_kva": "kVA", "potencia_reactiva_kvar": "kVAr", "energia_kwh": "kWh"}
            unidad = self.unidades.get(campo, regla.get("unidad", unidades_base.get(campo)))
            if not isinstance(unidad, str) or not unidad.strip():
                raise ValueError(f"Debe declararse la unidad de {campo}.")
        faltantes = set(self.requeridas) - set(self.variables)
        if faltantes:
            raise ValueError(f"Captura incompleta; faltan variables: {', '.join(sorted(faltantes))}.")
        try:
            datetime.fromisoformat(self.fecha_hora.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError):
            raise ValueError("La captura debe incluir fecha y hora ISO 8601.") from None


class ProveedorSimulado:
    """Fuente reproducible de datos sintéticos; nunca declara conexión física."""

    identificador = "simulador"

    def __init__(self, generador, *, esquema=None, requeridas=()):
        if not callable(generador):
            raise ValueError("El generador debe ser invocable.")
        self._generador = generador
        self.esquema = esquema or {}
        self.requeridas = tuple(requeridas)

    @property
    def conectado(self):
        return False

    def leer(self):
        variables = self._generador()
        if not isinstance(variables, dict):
            raise ValueError("El simulador debe devolver variables como diccionario.")
        unidades = {"tension_v": "V", "corriente_a": "A", "corriente_arranque_a": "A",
                    "frecuencia_hz": "Hz", "factor_potencia": "1", "potencia_activa_kw": "kW",
                    "potencia_aparente_kva": "kVA", "potencia_reactiva_kvar": "kVAr", "energia_kwh": "kWh"}
        unidades.update({k: v.get("unidad") for k, v in self.esquema.items()})
        return CapturaSensor(self.identificador, variables, origen_dato="simulado",
                             unidades={campo: unidades[campo] for campo in variables if unidades.get(campo)},
                             requeridas=self.requeridas, esquema=self.esquema)
