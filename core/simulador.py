import math


ESCENARIOS = {
    "normal": {
        "factor_corriente": 0.80,
        "factor_tension": 1.00,
        "factor_frecuencia": 1.00,
        "factor_potencia_maximo": 1.00
    },
    "sobrecorriente": {
        "factor_corriente": 1.40,
        "factor_tension": 1.00,
        "factor_frecuencia": 1.00,
        "factor_potencia_maximo": 0.78
    },
    "tension_baja": {
        "factor_corriente": 0.90,
        "factor_tension": 0.85,
        "factor_frecuencia": 1.00,
        "factor_potencia_maximo": 0.82
    },
    "frecuencia_baja": {
        "factor_corriente": 0.90,
        "factor_tension": 1.00,
        "factor_frecuencia": 0.94,
        "factor_potencia_maximo": 0.82
    },
    "arranque": {
        "factor_corriente": 0.90,
        "factor_tension": 1.00,
        "factor_frecuencia": 1.00,
        "factor_potencia_maximo": 0.75
    }
}


def generar_lectura(maquina, tipo_escenario="normal", duracion_h=1.0):
    """
    Genera una lectura el?ctrica simulada.
    No representa una medici?n real de la instalaci?n.
    """

    if tipo_escenario not in ESCENARIOS:
        raise ValueError(
            f"Escenario no reconocido: {tipo_escenario}"
        )

    try:
        duracion_h = float(duracion_h)
    except (TypeError, ValueError):
        raise ValueError("La duraci?n debe ser num?rica.")

    if not math.isfinite(duracion_h) or duracion_h <= 0:
        raise ValueError("La duraci?n debe ser mayor que cero.")

    tension_nominal = maquina.get("tension_nominal_v")
    corriente_nominal = maquina.get("corriente_nominal_a")
    fases = maquina.get("fases")
    frecuencia_nominal = maquina.get("frecuencia_nominal_hz") or 50
    fp_nominal = maquina.get("factor_potencia")

    if tension_nominal is None or float(tension_nominal) <= 0:
        raise ValueError("La m?quina necesita una tensi?n nominal v?lida.")

    if corriente_nominal is None or float(corriente_nominal) <= 0:
        raise ValueError("La m?quina necesita una corriente nominal v?lida.")

    if fases not in (1, 3):
        raise ValueError("Las fases deben ser 1 o 3.")

    if fp_nominal is None or not 0 < float(fp_nominal) <= 1:
        raise ValueError("La m?quina necesita un factor de potencia entre 0 y 1.")

    tension_nominal = float(tension_nominal)
    corriente_nominal = float(corriente_nominal)
    frecuencia_nominal = float(frecuencia_nominal)
    fp_nominal = float(fp_nominal)
    fases = int(fases)

    if frecuencia_nominal <= 0:
        raise ValueError("La frecuencia nominal debe ser mayor que cero.")

    config = ESCENARIOS[tipo_escenario]

    tension = tension_nominal * config["factor_tension"]
    corriente = corriente_nominal * config["factor_corriente"]
    frecuencia = frecuencia_nominal * config["factor_frecuencia"]

    factor_potencia = min(
        fp_nominal,
        config["factor_potencia_maximo"]
    )

    corriente_arranque = None
    advertencias = []

    if tipo_escenario == "arranque":
        factor_min = maquina.get("factor_arranque_min")
        factor_max = maquina.get("factor_arranque_max")

        if factor_min is None or factor_max is None:
            advertencias.append(
                "No se calcul? la corriente de arranque: "
                "faltan los factores m?nimo y m?ximo de la m?quina."
            )
        else:
            factor_min = float(factor_min)
            factor_max = float(factor_max)

            if factor_min <= 0 or factor_max < factor_min:
                raise ValueError(
                    "El rango de factores de arranque no es v?lido."
                )

            factor_arranque = (factor_min + factor_max) / 2
            corriente_arranque = corriente_nominal * factor_arranque

    if fases == 3:
        potencia_aparente = (
            math.sqrt(3) * tension * corriente / 1000
        )
    else:
        potencia_aparente = tension * corriente / 1000

    potencia_activa = potencia_aparente * factor_potencia

    potencia_reactiva = math.sqrt(
        max(0, potencia_aparente ** 2 - potencia_activa ** 2)
    )

    energia = potencia_activa * duracion_h

    produccion_kg_h = float(maquina.get("produccion_kg_h") or 0)

    if produccion_kg_h < 0:
        raise ValueError("La producci?n no puede ser negativa.")

    produccion_ton = produccion_kg_h * duracion_h / 1000

    return {
        "tension_v": round(tension, 2),
        "corriente_a": round(corriente, 2),
        "corriente_arranque_a": (
            round(corriente_arranque, 2)
            if corriente_arranque is not None
            else None
        ),
        "frecuencia_hz": round(frecuencia, 2),
        "factor_potencia": round(factor_potencia, 3),
        "potencia_activa_kw": round(potencia_activa, 3),
        "potencia_aparente_kva": round(potencia_aparente, 3),
        "potencia_reactiva_kvar": round(potencia_reactiva, 3),
        "energia_kwh": round(energia, 3),
        "produccion_ton": round(produccion_ton, 3),
        "origen_dato": "simulado",
        "advertencias": advertencias
    }
