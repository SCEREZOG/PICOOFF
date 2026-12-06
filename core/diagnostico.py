"""Reglas configurables para detectar desviaciones sin afirmar causas físicas."""
import json
import math
from copy import deepcopy
from pathlib import Path


RUTA_CONFIG = Path(__file__).resolve().parent.parent / "data" / "config.json"


def _configuracion():
    try:
        return json.loads(RUTA_CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _numero(nombre, valor):
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser numérico.")
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{nombre} debe ser numérico.") from None
    if not math.isfinite(numero):
        raise ValueError(f"{nombre} debe ser finito.")
    return numero


def analizar_lectura(maquina, lectura, limites=None):
    """Devuelve anomalías sustentadas por umbrales documentados.

    Precedencia de reglas: parámetros explícitos, ficha de máquina, tipo de
    equipo y reglas generales. Una regla usa `minimo`, `maximo` o referencia
    nominal con tolerancia; `severidad_media_pct` y `severidad_alta_pct`
    clasifican la desviación relativa sobre el límite excedido.
    """
    if not isinstance(maquina, dict) or not isinstance(lectura, dict):
        raise ValueError("Máquina y lectura deben ser diccionarios.")
    config = _configuracion()
    reglas = deepcopy(config.get("reglas_diagnostico", {}))
    tipo = maquina.get("tipo_equipo") or maquina.get("tipo")
    reglas.update(config.get("reglas_diagnostico_por_tipo", {}).get(tipo, {}))
    reglas.update(maquina.get("limites_diagnostico", {}))
    if limites is not None:
        if not isinstance(limites, dict):
            raise ValueError("Los límites deben ser un diccionario.")
        reglas.update(limites)

    hallazgos = []
    for variable, regla in reglas.items():
        if not isinstance(regla, dict):
            raise ValueError(f"La regla de {variable} debe ser un diccionario.")
        if "unidad" not in regla or not isinstance(regla["unidad"], str) or not regla["unidad"].strip():
            raise ValueError(f"La regla de {variable} debe declarar su unidad.")
        if "severidad_media_pct" not in regla or "severidad_alta_pct" not in regla:
            raise ValueError(f"La regla de {variable} debe declarar sus umbrales de severidad.")
        umbral_media = _numero("severidad_media_pct", regla["severidad_media_pct"])
        umbral_alta = _numero("severidad_alta_pct", regla["severidad_alta_pct"])
        if umbral_media < 0 or umbral_alta < umbral_media:
            raise ValueError(f"Umbrales de severidad inválidos para {variable}.")
        for clave in ("minimo", "maximo"):
            if regla.get(clave) is not None:
                regla[clave] = _numero(clave, regla[clave])
        if regla.get("minimo") is not None and regla.get("maximo") is not None and regla["minimo"] > regla["maximo"]:
            raise ValueError(f"Límites inválidos para {variable}: mínimo mayor que máximo.")
        if regla.get("tolerancia_pct") is not None:
            proporcion = _numero("tolerancia_pct", regla["tolerancia_pct"])
            if proporcion < 0 or proporcion >= 1:
                raise ValueError("tolerancia_pct debe estar entre 0 y 1.")
        if regla.get("tolerancia_absoluta") is not None and _numero("tolerancia_absoluta", regla["tolerancia_absoluta"]) < 0:
            raise ValueError("tolerancia_absoluta no puede ser negativa.")
        if variable not in lectura or lectura[variable] is None:
            continue
        valor = _numero(variable, lectura[variable])
        if valor < 0:
            raise ValueError(f"{variable} no puede ser negativo.")

        minimo = regla.get("minimo")
        maximo = regla.get("maximo")
        referencia = regla.get("referencia_maquina")
        if referencia:
            nominal = maquina.get(referencia)
            if nominal is None:
                continue
            nominal = _numero(referencia, nominal)
            if nominal <= 0:
                raise ValueError(f"La referencia {referencia} debe ser mayor que cero.")
            tolerancia = regla.get("tolerancia_pct")
            tolerancia_absoluta = regla.get("tolerancia_absoluta")
            if tolerancia is not None:
                tolerancia = _numero("tolerancia_pct", tolerancia)
                if tolerancia < 0 or tolerancia >= 1:
                    raise ValueError("tolerancia_pct debe estar entre 0 y 1.")
                minimo = nominal * (1 - tolerancia)
                maximo = nominal * (1 + tolerancia)
            elif tolerancia_absoluta is not None:
                tolerancia_absoluta = _numero("tolerancia_absoluta", tolerancia_absoluta)
                if tolerancia_absoluta < 0:
                    raise ValueError("tolerancia_absoluta no puede ser negativa.")
                minimo = nominal - tolerancia_absoluta
                maximo = nominal + tolerancia_absoluta
            elif minimo is None and maximo is None:
                maximo = nominal
        if minimo is not None:
            minimo = _numero("mínimo", minimo)
        if maximo is not None:
            maximo = _numero("máximo", maximo)
        if minimo is not None and maximo is not None and minimo > maximo:
            raise ValueError(f"Límites inválidos para {variable}: mínimo mayor que máximo.")
        if minimo is None and maximo is None:
            raise ValueError(f"La regla de {variable} debe tener un límite o referencia.")
        referencia_aplicada = maximo if maximo is not None and valor > maximo else minimo
        if (minimo is None or valor >= minimo) and (maximo is None or valor <= maximo):
            continue
        desviacion = abs(valor - referencia_aplicada) / max(abs(referencia_aplicada), 1e-12)
        severidad = "Alta" if desviacion >= umbral_alta else "Media" if desviacion >= umbral_media else "Baja"
        etiqueta = regla.get("nombre", variable.replace("_", " ").capitalize())
        sentido = "inferior al mínimo" if minimo is not None and valor < minimo else "superior al máximo"
        criterio = (f"{minimo:g}–{maximo:g} {regla['unidad']}" if minimo is not None and maximo is not None
                    else f"≥ {minimo:g} {regla['unidad']}" if maximo is None
                    else f"≤ {maximo:g} {regla['unidad']}")
        hallazgos.append({
            "tipo_anomalia": regla.get("tipo_anomalia", f"{etiqueta} fuera de límite"),
            "severidad": severidad,
            "variable_afectada": etiqueta,
            "valor_detectado": valor,
            "valor_referencia": referencia_aplicada,
            "unidad": regla["unidad"],
            "detalle": f"{etiqueta}: {valor:g} {regla['unidad']}, {sentido}; criterio configurado {criterio}.",
            "causa_probable": "No determinada: esta desviación por sí sola no confirma una causa física.",
            "causa_confirmada": False,
            "recomendacion": regla.get("recomendacion", "Validar la lectura, la unidad y los límites de placa antes de intervenir."),
            "origen_dato": lectura.get("origen_dato", "no_especificado"),
            "impacto_estimado_bs": None,
        })
    return hallazgos


def diagnosticar(lecturas, totales, maquinas, config):
    """Adaptador del motor común para el panel legado de simulación."""
    from core.simulador import ficha

    reglas = config.get("reglas_diagnostico", {})
    salida = []
    ultimas = lecturas.sort_values("t").groupby("maquina").tail(1)
    indice_maquinas = maquinas.set_index(maquinas["id"].astype(str), drop=False)
    campos = {
        "corriente_operacion_a": "corriente_a", "tension_v": "tension_v",
        "frecuencia_hz": "frecuencia_hz", "cos_phi": "factor_potencia",
        "potencia_kw": "potencia_activa_kw", "potencia_kva": "potencia_aparente_kva",
        "potencia_kvar": "potencia_reactiva_kvar",
    }
    for _, fila in ultimas.iterrows():
        codigo = str(fila["maquina"])
        if codigo not in indice_maquinas.index:
            continue
        m = indice_maquinas.loc[codigo]
        ficha_motor = ficha(m, config)
        maquina = {**m.to_dict(), "corriente_nominal_a": ficha_motor["corriente_nominal_a"],
                   "tension_nominal_v": ficha_motor["tension_v"],
                   "frecuencia_nominal_hz": ficha_motor["frecuencia_hz"],
                   "potencia_kw": float(m["potencia_kw"])}
        lectura = {destino: fila[origen] for origen, destino in campos.items() if origen in fila.index}
        lectura["origen_dato"] = fila.get("origen_dato", "simulado")
        limites_maquina = m.get("limites_diagnostico", {})
        hallazgos = analizar_lectura(maquina, lectura, limites=limites_maquina or None)
        for h in hallazgos:
            salida.append({
                "maquina": f"{codigo} {m['nombre']}",
                "tipo_anomalia": h["tipo_anomalia"],
                "problema": h["tipo_anomalia"],
                "detalle": h["detalle"],
                "variable_afectada": h["variable_afectada"],
                "variable": h["variable_afectada"],
                "valor_detectado": h["valor_detectado"], "valor_referencia": h["valor_referencia"],
                "unidad": h["unidad"],
                "causa_probable": h["causa_probable"],
                "causa": h["causa_probable"],
                "recomendacion": h["recomendacion"],
                "propuesta": h["recomendacion"],
                "severidad": h["severidad"], "kvar": None,
                "origen_dato": h["origen_dato"], "causa_confirmada": False,
                "impacto_estimado_bs": h["impacto_estimado_bs"],
            })
    return salida
