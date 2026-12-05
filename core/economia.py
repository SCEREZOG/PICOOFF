from math import isfinite


def _numero(nombre, valor, minimo=0):
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser numérico.")

    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{nombre} debe ser numérico.")

    if not isfinite(numero) or numero < minimo:
        raise ValueError(f"{nombre} debe ser finito y no negativo.")

    return numero


def calcular_factura(
    energia_kwh,
    demanda_kw,
    tarifa_energia_bs_kwh,
    tarifa_demanda_bs_kw,
    cargo_fijo_bs=0
):
    """
    Estima el costo eléctrico del período analizado.

    Las tarifas deben corresponder a la factura vigente
    de la empresa. No incluye impuestos ni otros cargos
    que no se hayan ingresado expresamente.
    """

    energia = _numero("Energía", energia_kwh)
    demanda = _numero("Demanda", demanda_kw)
    tarifa_energia = _numero(
        "Tarifa de energía", tarifa_energia_bs_kwh
    )
    tarifa_demanda = _numero(
        "Tarifa de demanda", tarifa_demanda_bs_kw
    )
    cargo_fijo = _numero("Cargo fijo", cargo_fijo_bs)

    costo_energia = energia * tarifa_energia
    costo_demanda = demanda * tarifa_demanda
    total = costo_energia + costo_demanda + cargo_fijo

    return {
        "estado": "estimacion",
        "origen": "tarifas_ingresadas",
        "energia_kwh": energia,
        "demanda_kw": demanda,
        "costo_energia_bs": round(costo_energia, 2),
        "costo_demanda_bs": round(costo_demanda, 2),
        "cargo_fijo_bs": round(cargo_fijo, 2),
        "total_estimado_bs": round(total, 2),
        "advertencia": (
            "Estimación parcial: verificar impuestos, "
            "otros cargos y condiciones de facturación "
            "en la factura vigente."
        )
    }


def comparar_facturas(antes, despues):
    """Compara dos estimaciones de factura."""

    if not isinstance(antes, dict) or not isinstance(despues, dict):
        raise ValueError("Ambas facturas deben ser diccionarios.")

    total_antes = _numero(
        "Total anterior", antes.get("total_estimado_bs")
    )
    total_despues = _numero(
        "Total posterior", despues.get("total_estimado_bs")
    )

    diferencia = total_antes - total_despues

    return {
        "estado": "estimacion",
        "costo_antes_bs": round(total_antes, 2),
        "costo_despues_bs": round(total_despues, 2),
        "ahorro_estimado_bs": round(max(diferencia, 0), 2),
        "incremento_estimado_bs": round(max(-diferencia, 0), 2),
        "variacion_porcentual": (
            round((diferencia / total_antes) * 100, 2)
            if total_antes > 0 else None
        ),
        "advertencia": (
            "La diferencia es una estimación y no representa "
            "un ahorro verificado en factura."
        )
    }
