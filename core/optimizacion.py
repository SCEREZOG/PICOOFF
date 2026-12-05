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
    tarifa_energia_bs_kwh,
    tarifa_potencia_bs_kw_mes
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
    tarifa_energia = _validar_numero(
        "Tarifa de energía", tarifa_energia_bs_kwh
    )
    tarifa_potencia = _validar_numero(
        "Tarifa de potencia", tarifa_potencia_bs_kw_mes
    )

    if horas_vacio > 24 * 31:
        raise ValueError("Las horas en vacío superan un mes completo.")

    if reduccion_demanda > demanda:
        raise ValueError("La reducción de demanda supera la demanda actual.")

    energia_evitable = potencia_vacio * horas_vacio

    if energia_evitable > energia:
        raise ValueError(
            "La energía evitable supera la energía de referencia."
        )

    ahorro_vacio = energia_evitable * tarifa_energia

    estrategia_vacio = {
        "estrategia": "Reducción de funcionamiento en vacío",
        "demanda_antes_kw": demanda,
        "demanda_despues_kw": demanda,
        "energia_antes_kwh": energia,
        "energia_despues_kwh": energia - energia_evitable,
        "energia_evitada_kwh": energia_evitable,
        "ahorro_estimado_bs": ahorro_vacio,
        "unidad_ahorro": "Bs por período analizado",
        "supuestos": [
            "La potencia en vacío y las horas indicadas son correctas.",
            "La energía evitable no se consume después de aplicar la medida.",
            "La demanda máxima no cambia en esta estimación."
        ]
    }

    ahorro_demanda = reduccion_demanda * tarifa_potencia

    estrategia_arranque = {
        "estrategia": "Arranque escalonado de motores",
        "demanda_antes_kw": demanda,
        "demanda_despues_kw": demanda - reduccion_demanda,
        "energia_antes_kwh": energia,
        "energia_despues_kwh": energia,
        "energia_evitada_kwh": 0.0,
        "ahorro_estimado_bs": ahorro_demanda,
        "unidad_ahorro": "Bs por mes, si reduce la demanda facturable",
        "supuestos": [
            "La reducción de demanda indicada es técnicamente alcanzable.",
            "La demanda reducida afecta la demanda facturada.",
            "El consumo de energía permanece igual."
        ]
    }

    return {
        "estado": "estimacion",
        "origen_dato": "parametros_ingresados",
        "recomendaciones": [
            estrategia_vacio,
            estrategia_arranque
        ],
        "advertencia": (
            "Resultados estimados. Deben validarse con mediciones, "
            "condiciones operativas y tarifas vigentes de la empresa."
        )
    }
