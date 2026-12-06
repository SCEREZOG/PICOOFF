import math
import json
from pathlib import Path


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

    if isinstance(duracion_h, bool):
        raise ValueError("La duración debe ser numérica.")
    try:
        duracion_h = float(duracion_h)
    except (TypeError, ValueError):
        raise ValueError("La duraci?n debe ser num?rica.")

    if not math.isfinite(duracion_h) or duracion_h <= 0:
        raise ValueError("La duraci?n debe ser mayor que cero.")

    if not isinstance(maquina, dict):
        raise ValueError("La ficha de máquina debe ser un diccionario.")
    tension_nominal = maquina.get("tension_nominal_v")
    corriente_nominal = maquina.get("corriente_nominal_a")
    fases = maquina.get("fases")
    frecuencia_nominal = maquina.get("frecuencia_nominal_hz")
    if frecuencia_nominal is None:
        frecuencia_nominal = 50
    fp_nominal = maquina.get("factor_potencia")

    def positivo(campo, valor):
        if isinstance(valor, bool) or valor is None:
            raise ValueError(f"La máquina necesita {campo} válido.")
        try:
            numero = float(valor)
        except (TypeError, ValueError):
            raise ValueError(f"{campo} debe ser numérico.") from None
        if not math.isfinite(numero) or numero <= 0:
            raise ValueError(f"{campo} debe ser finito y mayor que cero.")
        return numero

    tension_nominal = positivo("tensión nominal", tension_nominal)
    corriente_nominal = positivo("corriente nominal", corriente_nominal)

    if isinstance(fases, bool) or fases not in (1, 3):
        raise ValueError("Las fases deben ser 1 o 3.")

    if isinstance(fp_nominal, bool) or fp_nominal is None:
        raise ValueError("La máquina necesita un factor de potencia entre 0 y 1.")
    try:
        fp_nominal = float(fp_nominal)
    except (TypeError, ValueError):
        raise ValueError("El factor de potencia debe ser numérico.") from None
    if not math.isfinite(fp_nominal) or not 0 < fp_nominal <= 1:
        raise ValueError("La m?quina necesita un factor de potencia entre 0 y 1.")

    frecuencia_nominal = positivo("frecuencia nominal", frecuencia_nominal)
    fases = int(fases)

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
            factor_min = positivo("factor de arranque mínimo", factor_min)
            factor_max = positivo("factor de arranque máximo", factor_max)

            if factor_min <= 0 or factor_max < factor_min:
                raise ValueError(
                    "El rango de factores de arranque no es v?lido."
                )

            ruta_config = Path(__file__).resolve().parent.parent / "data" / "config.json"
            try:
                config_arranque = json.loads(ruta_config.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                config_arranque = {}
            multiplicadores = config_arranque.get("multiplicador_arranque", {})
            tipo_arranque = maquina.get("tipo_arranque")
            multiplicador = multiplicadores.get(tipo_arranque)
            if multiplicador is None:
                advertencias.append("No se calculó la corriente de arranque: falta un multiplicador configurado para el tipo de arranque.")
                multiplicador = None
            factor_arranque = (factor_min + factor_max) / 2
            if multiplicador is not None:
                multiplicador = positivo("multiplicador de arranque", multiplicador)
                factor_arranque = max(1, factor_arranque * multiplicador)
            else:
                factor_arranque = None
            corriente_arranque = corriente_nominal * factor_arranque if factor_arranque is not None else None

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

    produccion_raw = maquina.get("produccion_kg_h")
    produccion_kg_h = 0.0 if produccion_raw is None else float(produccion_raw)
    if not math.isfinite(produccion_kg_h) or produccion_kg_h < 0:
        raise ValueError("La producción debe ser finita y no negativa.")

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


def ficha(maquina, config):
    """Normaliza una ficha de máquina y declara la procedencia de magnitudes derivadas.

    Mantiene los nombres históricos que consumen las páginas y añade los nombres
    del modelo normalizado para que el cálculo no dependa del formato CSV.
    """
    def convertir(campo, valor):
        if valor is None:
            return None
        try:
            numero = float(valor)
        except (TypeError, ValueError):
            raise ValueError(f"{campo} debe ser numérico.") from None
        if math.isnan(numero):
            return None
        if not math.isfinite(numero):
            raise ValueError(f"{campo} debe ser finito.")
        return numero

    def dato(campo):
        return convertir(campo, maquina.get(campo))

    tension = dato("tension_v")
    fases = maquina.get("fases")
    fp = dato("cos_phi")
    eficiencia = dato("eficiencia_pct")
    potencia = dato("potencia_kw")
    if tension is None or tension <= 0:
        raise ValueError("La tensión nominal debe ser mayor que cero.")
    if isinstance(fases, bool) or fases not in (1, 3):
        raise ValueError("Las fases deben ser 1 o 3.")
    if fp is None or not 0 < fp <= 1:
        raise ValueError("Hace falta un factor de potencia válido en la ficha.")
    frecuencia = dato("frecuencia_hz")
    if frecuencia is None:
        frecuencia = convertir("frecuencia_nominal_hz", config.get("frecuencia_nominal_hz", 50))
    if frecuencia is None or frecuencia <= 0:
        raise ValueError("La frecuencia nominal debe ser mayor que cero.")
    corriente_placa = dato("corriente_nominal_a")
    if corriente_placa is None:
        if eficiencia is None or not 0 < eficiencia <= 100:
            raise ValueError("Sin corriente de placa se requiere una eficiencia válida para calcular la corriente.")
        if potencia is None or potencia <= 0:
            raise ValueError("Sin corriente de placa se requiere potencia nominal válida.")
        divisor = (math.sqrt(3) if fases == 3 else 1) * tension * fp * (eficiencia / 100)
        corriente = potencia * 1000 / divisor
        de_placa = False
    else:
        if corriente_placa <= 0:
            raise ValueError("La corriente nominal de placa debe ser mayor que cero.")
        corriente = corriente_placa
        de_placa = True
    factor = dato("factor_arranque")
    if factor is not None and factor <= 0:
        raise ValueError("El factor de arranque debe ser mayor que cero.")
    multiplicadores = config.get("multiplicador_arranque", {})
    if not isinstance(multiplicadores, dict):
        raise ValueError("multiplicador_arranque debe ser un diccionario.")
    multiplicador = multiplicadores.get(maquina.get("tipo_arranque"))
    if multiplicador is not None:
        try:
            multiplicador = float(multiplicador)
        except (TypeError, ValueError):
            raise ValueError("El multiplicador de arranque debe ser numérico.") from None
        if not math.isfinite(multiplicador) or multiplicador <= 0:
            raise ValueError("El multiplicador de arranque debe ser finito y positivo.")
    factor_efectivo = max(1, factor * multiplicador) if factor is not None and multiplicador is not None else None
    return {
        "tension_v": tension,
        "tension_nominal_v": tension,
        "fases": fases,
        "tipo_arranque": maquina.get("tipo_arranque"),
        "frecuencia_hz": frecuencia,
        "corriente_nominal_a": corriente,
        "corriente_de_placa": de_placa,
        "origen_corriente_nominal": "placa" if de_placa else "calculada_desde_ficha",
        "factor_arranque_efectivo": factor_efectivo,
    }


def simular_arranque(maquinas, config, escalonado=False, fallas=None):
    """Genera una serie temporal explícitamente simulada para la vista heredada."""
    import pandas as pd
    fallas = fallas or {}
    fichas = {str(m["id"]): ficha(m, config) for _, m in maquinas.iterrows()}
    duracion = int(config.get("duracion_simulacion_s", 300))
    retardo = int(config.get("retardo_escalonado_s", 30)) if escalonado else 0
    if duracion <= 0 or retardo < 0:
        raise ValueError("La duración y el retardo de simulación deben ser válidos.")
    filas = []
    for segundo in range(duracion):
        for _, maquina in maquinas.iterrows():
            codigo = str(maquina["id"])
            inicio = int(maquinas.index.get_loc(maquina.name)) * retardo
            if segundo < inicio:
                continue
            ficha_motor = fichas[codigo]
            nominal_a = ficha_motor["corriente_nominal_a"]
            fp_nominal = float(maquina.get("cos_phi") or 1)
            tension_nominal = float(maquina["tension_v"])
            frecuencia = float(maquina.get("frecuencia_hz") or config.get("frecuencia_nominal_hz", 50))
            factor_i = 0.80
            factor_v = 1.0
            fp = fp_nominal
            if str(fallas.get("sobrecorriente", "")) == codigo:
                factor_i = ESCENARIOS["sobrecorriente"]["factor_corriente"]
                fp = min(fp, ESCENARIOS["sobrecorriente"]["factor_potencia_maximo"])
            if fallas.get("caida_tension"):
                factor_v = ESCENARIOS["tension_baja"]["factor_tension"]
                fp = min(fp, ESCENARIOS["tension_baja"]["factor_potencia_maximo"])
            # Una máquina elegida para operación en vacío se representa como
            # escenario sintético; este coeficiente no es una lectura real.
            if str(fallas.get("vacio", "")) == codigo:
                factor_i = 0.25
            corriente = nominal_a * factor_i
            tension = tension_nominal * factor_v
            raiz = math.sqrt(3) if int(maquina["fases"]) == 3 else 1
            si_arranca = segundo == inicio
            factor_arranque = ficha_motor["factor_arranque_efectivo"]
            corriente_visible = nominal_a * factor_arranque if si_arranca and factor_arranque is not None else corriente
            kva = raiz * tension * corriente_visible / 1000
            kw = kva * fp
            kvar = math.sqrt(max(kva*kva - kw*kw, 0))
            # Pulso de arranque: el factor proviene de la ficha y del
            # multiplicador explícito configurado por tipo de arranque.
            filas.append({"t": segundo, "maquina": codigo, "corriente_a": corriente_visible,
                          "corriente_operacion_a": corriente, "tension_v": tension,
                          "frecuencia_hz": frecuencia, "cos_phi": fp,
                          "potencia_kw": kw, "potencia_kva": kva, "potencia_kvar": kvar,
                          "origen_dato": "simulado",
                          "advertencia": "Factor de arranque no disponible; no se sintetizó un pulso de arranque." if si_arranca and factor_arranque is None else None})
    return pd.DataFrame(filas)


def totales_planta(lecturas):
    return (lecturas.groupby("t", as_index=False)
            .agg(corriente_total_a=("corriente_a", "sum"), potencia_total_kw=("potencia_kw", "sum"),
                 tension_v=("tension_v", "mean"), frecuencia_hz=("frecuencia_hz", "mean")))
