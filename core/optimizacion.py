from math import isfinite

def _validar_numero(nombre, valor, minimo=0):
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser numérico.")

    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{nombre} debe ser numérico.")

    if not isfinite(numero) or numero < minimo:
        raise ValueError(f"{nombre} debe ser mayor o igual a {minimo}.")

    return numero

def generar_recomendaciones(
    demanda_actual_kw,
    energia_actual_kwh,
    potencia_vacio_kw,
    horas_vacio,
    reduccion_demanda_kw,
    tarifa_energia_bs_kwh=None,
    tarifa_potencia_bs_kw_mes=None,
    factor_potencia_actual=None,
    factor_potencia_objetivo=None,
    potencia_activa_kw=None,
    tarifa_penalizacion_reactiva_bs_kvarh=None,
    horas_periodo_reactiva=None,
    origen_datos="parametros_ingresados",
    fuente_tarifas=None
):
    """
    Calcula dos oportunidades de optimización.

    Los resultados son estimaciones y dependen de los datos ingresados.
    No representan mediciones ni ahorros garantizados.
    """

    demanda = _validar_numero("Demanda actual", demanda_actual_kw)
    energia = _validar_numero("Energía actual", energia_actual_kwh)
    potencia_vacio = _validar_numero("Potencia en vacío", potencia_vacio_kw)
    horas_vacio = _validar_numero("Horas en vacío", horas_vacio)
    reduccion_demanda = _validar_numero(
        "Reducción de demanda", reduccion_demanda_kw
    )
    tarifa_energia = None if tarifa_energia_bs_kwh is None else _validar_numero("Tarifa de energía", tarifa_energia_bs_kwh)
    tarifa_potencia = None if tarifa_potencia_bs_kw_mes is None else _validar_numero("Tarifa de potencia", tarifa_potencia_bs_kw_mes)
    if origen_datos not in ("simulado", "real", "mixto", "parametros_ingresados"):
        raise ValueError("origen_datos inválido.")

    if horas_vacio > 24 * 31:
        raise ValueError("Las horas en vacío superan un mes completo.")

    if reduccion_demanda > demanda:
        raise ValueError("La reducción de demanda supera la demanda actual.")

    energia_evitable = potencia_vacio * horas_vacio

    if energia_evitable > energia:
        raise ValueError(
            "La energía evitable supera la energía de referencia."
        )

    ahorro_vacio = energia_evitable * tarifa_energia if tarifa_energia is not None else None

    estrategia_vacio = {
        "estrategia": "Reducción de funcionamiento en vacío",
        "demanda_antes_kw": demanda,
        "demanda_despues_kw": demanda,
        "energia_antes_kwh": energia,
        "energia_despues_kwh": energia - energia_evitable,
        "origen_datos": origen_datos,
        "fuente_tarifas": fuente_tarifas,
        "energia_evitada_kwh": energia_evitable,
        "ahorro_estimado_bs": ahorro_vacio,
        "unidad_ahorro": "Bs por período analizado",
        "supuestos": [
            "La potencia en vacío y las horas indicadas son correctas.",
            "La energía evitable no se consume después de aplicar la medida.",
            "La demanda máxima no cambia en esta estimación."
        ]
    }

    ahorro_demanda = reduccion_demanda * tarifa_potencia if tarifa_potencia is not None else None

    estrategia_arranque = {
        "estrategia": "Arranque escalonado de motores",
        "demanda_antes_kw": demanda,
        "demanda_despues_kw": demanda - reduccion_demanda,
        "energia_antes_kwh": energia,
        "energia_despues_kwh": energia,
        "origen_datos": origen_datos,
        "fuente_tarifas": fuente_tarifas,
        "energia_evitada_kwh": 0.0,
        "ahorro_estimado_bs": ahorro_demanda,
        "unidad_ahorro": "Bs por mes, si reduce la demanda facturable",
        "supuestos": [
            "La reducción de demanda indicada es técnicamente alcanzable.",
            "La demanda reducida afecta la demanda facturada.",
            "El consumo de energía permanece igual."
        ]
    }

    recomendaciones = [estrategia_vacio, estrategia_arranque]
    if factor_potencia_actual is not None or factor_potencia_objetivo is not None:
        fp_actual = _validar_numero("Factor de potencia actual", factor_potencia_actual, 0)
        fp_objetivo = _validar_numero("Factor de potencia objetivo", factor_potencia_objetivo, 0)
        if not 0 < fp_actual <= 1 or not 0 < fp_objetivo <= 1:
            raise ValueError("Los factores de potencia deben estar entre 0 y 1.")
        if fp_objetivo < fp_actual:
            raise ValueError("El objetivo de factor de potencia no puede ser inferior al actual.")
        potencia = _validar_numero("Potencia activa para compensación", potencia_activa_kw)
        import math
        kvar_estimados = potencia * (math.tan(math.acos(fp_actual)) - math.tan(math.acos(fp_objetivo)))
        ahorro = None
        if tarifa_penalizacion_reactiva_bs_kvarh is not None and horas_periodo_reactiva is not None:
            tarifa_reactiva = _validar_numero("Tarifa de penalización reactiva", tarifa_penalizacion_reactiva_bs_kvarh)
            horas_periodo = _validar_numero("Horas del período de penalización", horas_periodo_reactiva)
            ahorro = max(kvar_estimados, 0) * horas_periodo * tarifa_reactiva
        recomendaciones.append({
            "estrategia": "Evaluación de corrección del factor de potencia",
            "factor_potencia_actual": fp_actual,
            "factor_potencia_objetivo": fp_objetivo,
            "potencia_activa_referencia_kw": potencia,
            "compensacion_reactiva_kvar_estimada": round(max(kvar_estimados, 0), 4),
            "ahorro_estimado_bs": ahorro,
            "origen_datos": origen_datos,
            "fuente_tarifas": fuente_tarifas,
            "supuestos": ["La potencia activa indicada y los factores de potencia corresponden al mismo punto y condición de operación.", "La compensación indicada es una estimación teórica; dimensionamiento y protecciones requieren evaluación técnica."],
            "advertencia": "No se calcula ahorro monetario sin tarifa y duración explícitas del período de penalización reactiva."
        })

    return {
        "estado": "estimacion_parcial" if tarifa_energia is None or tarifa_potencia is None else "estimacion",
        "origen_dato": "parametros_ingresados",
        "fuente_tarifas": fuente_tarifas,
        "recomendaciones": recomendaciones,
        "conceptos_faltantes": [k for k, v in (("tarifa_energia", tarifa_energia), ("tarifa_potencia", tarifa_potencia)) if v is None],
        "advertencia": "Los importes son estimados. Deben verificarse los datos operativos y tarifas aplicables; los ahorros no están medidos." if tarifa_energia is not None and tarifa_potencia is not None else "Se calcularon cambios físicos estimados, sin importes para las tarifas que faltan. No es un ahorro medido."
    }
