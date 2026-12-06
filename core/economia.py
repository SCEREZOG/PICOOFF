"""Estimaciones eléctricas transparentes; no sustituye una factura."""
from math import isfinite


def _numero(nombre, valor, minimo=0):
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser numérico.")
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{nombre} debe ser numérico.") from None
    if not isfinite(numero) or numero < minimo:
        raise ValueError(f"{nombre} debe ser finito y no negativo.")
    return numero


def calcular_factura(energia_kwh, demanda_kw=0, tarifa_energia_bs_kwh=None,
                     tarifa_demanda_bs_kw=None, cargo_fijo_bs=0,
                     tarifa=None, origen_lecturas="no_especificado",
                     periodo=None, conceptos_faltantes=None):
    """Calcula con un catálogo tarifario o tasas manuales explícitas.

    Los resultados siempre son estimaciones. Una tarifa se incluye como
    trazabilidad y no se etiqueta como vigente/verificada por el cálculo.
    """
    energia = _numero("Energía", energia_kwh)
    demanda = _numero("Demanda", demanda_kw)
    if origen_lecturas not in ("simulado", "real", "mixto", "no_especificado", "parametros_ingresados"):
        raise ValueError("Origen de lecturas inválido.")
    desglose, faltantes = [], list(conceptos_faltantes or [])
    if tarifa:
        conceptos = tarifa.get("conceptos", [])
        disponibles = {c["codigo"]: c for c in conceptos if c.get("incluido", True)}
        for codigo in tarifa.get("conceptos_requeridos", []):
            if codigo not in disponibles:
                faltantes.append(codigo)
        subtotal = 0.0
        for c in conceptos:
            if not c.get("incluido", True):
                continue
            base = c["base_calculo"]
            if base == "energia_kwh":
                cantidad = energia
            elif base == "demanda_kw":
                cantidad = demanda
            elif base == "periodo":
                cantidad = 1.0
            elif base == "subtotal":
                cantidad = subtotal
            else:
                raise ValueError(f"Base de cálculo no soportada: {base}")
            valor = _numero(f"Concepto {c['codigo']}", c["valor"])
            importe = cantidad * valor / 100 if base == "subtotal" else cantidad * valor
            desglose.append({"codigo": c["codigo"], "concepto": c["nombre"], "tipo": c["tipo"], "base_calculo": base, "valor_unitario": valor, "unidad": c["unidad"], "cantidad": cantidad, "importe_bs": round(importe, 6)})
            subtotal += importe
        fuente = tarifa.get("fuente")
        vigencia = {"desde": tarifa.get("vigencia_desde"), "hasta": tarifa.get("vigencia_hasta")}
        datos_tarifa = {k: tarifa.get(k) for k in ("id", "empresa", "distribuidora", "categoria", "nivel_tension", "resolucion", "verificada", "fecha_verificacion", "activa", "conceptos_requeridos")}
        total = subtotal
    else:
        datos_tarifa, fuente, vigencia = None, None, None
        total = 0.0
        faltantes.append("conceptos_no_informados_o_tarifa_no_documentada")
        if tarifa_energia_bs_kwh is None:
            faltantes.append("tarifa_energia")
        else:
            rate = _numero("Tarifa de energía", tarifa_energia_bs_kwh)
            importe = energia * rate
            total += importe
            desglose.append({"codigo": "energia", "concepto": "Energía ingresada manualmente", "tipo": "energia", "base_calculo": "energia_kwh", "valor_unitario": rate, "unidad": "Bs/kWh", "cantidad": energia, "importe_bs": round(importe, 6)})
        if tarifa_demanda_bs_kw is not None:
            rate = _numero("Tarifa de demanda", tarifa_demanda_bs_kw)
            importe = demanda * rate
            total += importe
            desglose.append({"codigo": "demanda", "concepto": "Demanda ingresada manualmente", "tipo": "demanda", "base_calculo": "demanda_kw", "valor_unitario": rate, "unidad": "Bs/kW", "cantidad": demanda, "importe_bs": round(importe, 6)})
        fijo = _numero("Cargo fijo", cargo_fijo_bs)
        if fijo:
            total += fijo
            desglose.append({"codigo": "cargo_fijo", "concepto": "Cargo fijo ingresado manualmente", "tipo": "fijo", "base_calculo": "periodo", "valor_unitario": fijo, "unidad": "Bs/período", "cantidad": 1, "importe_bs": round(fijo, 6)})
    if tarifa and not tarifa.get("verificada"):
        faltantes.append("verificacion_de_fuente")
    faltantes = list(dict.fromkeys(faltantes))
    return {
        "estado": "estimacion_parcial" if faltantes else "estimacion",
        "tipo_resultado": "estimacion_parcial" if faltantes else "estimacion_con_conceptos_registrados",
        "energia_kwh": energia, "demanda_kw": demanda,
        "desglose": desglose, "total_estimado_bs": round(total, 2),
        "tarifa_utilizada": datos_tarifa, "fuente": fuente,
        "vigencia": vigencia, "conceptos_faltantes": faltantes,
        "origen_lecturas": origen_lecturas, "periodo": periodo,
        "ahorro_verificado": False,
        "advertencia": "Estimación basada únicamente en conceptos registrados; no es una factura completa ni un ahorro medido." if faltantes else "Estimación; validar el período, los datos de entrada y la factura oficial."
    }


def comparar_facturas(antes, despues):
    if not isinstance(antes, dict) or not isinstance(despues, dict):
        raise ValueError("Ambas facturas deben ser diccionarios.")
    total_antes = _numero("Total anterior", antes.get("total_estimado_bs"))
    total_despues = _numero("Total posterior", despues.get("total_estimado_bs"))
    diferencia = total_antes - total_despues
    parcial = antes.get("estado") == "estimacion_parcial" or despues.get("estado") == "estimacion_parcial"
    return {"estado": "estimacion_parcial" if parcial else "estimacion", "costo_antes_bs": round(total_antes, 2), "costo_despues_bs": round(total_despues, 2), "ahorro_estimado_bs": round(max(diferencia, 0), 2), "incremento_estimado_bs": round(max(-diferencia, 0), 2), "variacion_porcentual": round(diferencia / total_antes * 100, 2) if total_antes else None, "ahorro_verificado": False, "advertencia": "Comparación de estimaciones; una o ambas facturas tienen conceptos faltantes." if parcial else "La diferencia es estimada y no representa un ahorro verificado en factura."}
