"""Simulación segundo a segundo del arranque de la planta: corriente, tensión,
potencias y factor de potencia de cada máquina durante los primeros minutos,
con arranque simultáneo o escalonado.

Complementa a core/simulador.py (lectura por escenario del backend): este
módulo es el que muestra el pico de demanda y cuánto baja al escalonar.
Usa la ficha técnica de data/maquinas.csv. Todos los datos son SIMULADOS.
"""
import math

import numpy as np
import pandas as pd

RAIZ3 = math.sqrt(3)



def factor_fases(fases):
    """√3 para trifásico, 1 para monofásico."""
    return RAIZ3 if int(fases) == 3 else 1.0


def corriente_nominal(potencia_kw, tension_v, cos_phi, eficiencia=1.0, fases=3):
    """Corriente que el motor toma de la red a plena carga.
    La potencia de placa es la que entrega en el eje; de la red toma P / η:
        trifásico:   I = P / (√3 · V · cos φ · η)
        monofásico:  I = P / (V · cos φ · η)"""
    return potencia_kw * 1000 / (factor_fases(fases) * tension_v * cos_phi * eficiencia)


def _dato(m, columna, por_defecto):
    """Dato de la ficha técnica; si la columna no existe o está vacía, el valor por defecto."""
    valor = m.get(columna)
    if valor is None or (isinstance(valor, str) and not valor.strip()) or pd.isna(valor):
        return por_defecto
    return valor


def ficha(m, config):
    """Datos eléctricos de una máquina (una fila de maquinas.csv), completando con
    config.json lo que la ficha no trae. Si hay corriente de placa se usa esa;
    si no, se calcula con potencia, tensión, cos φ, eficiencia y fases."""
    tension = float(_dato(m, "tension_v", config["tension_nominal_v"]))
    fases = int(_dato(m, "fases", 3))
    eficiencia = float(_dato(m, "eficiencia_pct", 100)) / 100
    i_placa = _dato(m, "corriente_nominal_a", None)
    if i_placa is not None:
        i_nom = float(i_placa)
    else:
        i_nom = corriente_nominal(m["potencia_kw"], tension, m["cos_phi"], eficiencia, fases)
    tipo = str(_dato(m, "tipo_arranque", "directo")).strip().lower()
    multiplicador = config.get("multiplicador_arranque", {}).get(tipo, 1.0)
    return {
        "tension_v": tension,
        "fases": fases,
        "frecuencia_hz": float(_dato(m, "frecuencia_hz", config["frecuencia_nominal_hz"])),
        "eficiencia": eficiencia,
        "corriente_nominal_a": i_nom,
        "corriente_de_placa": i_placa is not None,
        "tipo_arranque": tipo,
        "factor_arranque_efectivo": max(1.0, float(m["factor_arranque"]) * multiplicador),
        "horas_dia": _dato(m, "horas_dia", None),
    }


def tiempos_de_arranque(maquinas, escalonado, retardo_s, inicio_s=10):
    """Segundo en que arranca cada máquina.
    Simultáneo: todas en el mismo segundo. Escalonado: una cada `retardo_s` segundos."""
    if escalonado:
        return {m: inicio_s + i * retardo_s for i, m in enumerate(maquinas["id"])}
    return {m: inicio_s for m in maquinas["id"]}


def simular_arranque(maquinas, config, escalonado=False, fallas=None, semilla=1):
    """Devuelve un DataFrame con una fila por segundo y por máquina:
    t, maquina, tension_v, corriente_a, potencia_kw, potencia_kva, potencia_kvar,
    cos_phi, frecuencia_hz.

    fallas: diccionario opcional, por ejemplo
        {"vacio": "M3", "sobrecorriente": "M4", "caida_tension": True}
    """
    fallas = fallas or {}
    rng = np.random.default_rng(semilla)
    dur = config["duracion_simulacion_s"]
    vn = config["tension_nominal_v"]
    fn = config["frecuencia_nominal_hz"]
    arranques = tiempos_de_arranque(maquinas, escalonado, config["retardo_escalonado_s"])
    fichas = {m["id"]: ficha(m, config) for _, m in maquinas.iterrows()}

    filas = []
    for t in range(dur):
        # 1) corriente y cos φ de cada máquina en este segundo (sin caída de tensión todavía)
        estado = []
        for _, m in maquinas.iterrows():
            t0 = arranques[m["id"]]
            fp_nom = m["cos_phi"]
            i_nom = fichas[m["id"]]["corriente_nominal_a"]
            carga = 1.0
            if fallas.get("vacio") == m["id"]:
                carga, fp_nom = 0.35, 0.45          # motor girando casi sin trabajo
            if fallas.get("sobrecorriente") == m["id"]:
                carga = 1.25                         # posible falla mecánica
            if t < t0:
                i, fp = 0.0, 0.0                     # apagada
            else:
                dt = t - t0
                tau = 1.5                            # segundos que tarda en bajar el pico
                pico = fichas[m["id"]]["factor_arranque_efectivo"]
                i = i_nom * carga * (1 + (pico - 1) * math.exp(-dt / tau))
                fp = fp_nom - (fp_nom - 0.30) * math.exp(-dt / tau)   # al arrancar el cos φ es bajo
                i *= 1 + rng.normal(0, 0.01)
            estado.append((m["id"], i, fp))

        # 2) la corriente total produce caída de tensión en la alimentación
        i_total = sum(e[1] for e in estado)
        v = vn - config["caida_tension_por_amper"] * i_total
        if fallas.get("caida_tension"):
            v *= 0.87
        v *= 1 + rng.normal(0, 0.002)
        f = fn + rng.normal(0, 0.03)

        for mid, i, fp in estado:
            fm = fichas[mid]
            v_m = fm["tension_v"] * v / vn          # misma caída, en proporción a su tensión de placa
            s_kva = factor_fases(fm["fases"]) * v_m * i / 1000      # aparente: S = √3·V·I (o V·I)
            p_kw = s_kva * fp                                      # activa:   P = S·cos φ
            q_kvar = math.sqrt(max(s_kva ** 2 - p_kw ** 2, 0.0))   # reactiva: Q = √(S² − P²)
            filas.append({
                "t": t, "maquina": mid, "tension_v": round(v_m, 1),
                "corriente_a": round(i, 2), "potencia_kw": round(p_kw, 2),
                "potencia_kva": round(s_kva, 2), "potencia_kvar": round(q_kvar, 2),
                "cos_phi": round(fp, 3), "frecuencia_hz": round(f, 3),
            })
    return pd.DataFrame(filas)


def totales_planta(lecturas):
    """Suma por segundo: corriente total, potencia total y tensión de la planta."""
    return lecturas.groupby("t").agg(
        corriente_total_a=("corriente_a", "sum"),
        potencia_total_kw=("potencia_kw", "sum"),
        tension_v=("tension_v", "first"),
        frecuencia_hz=("frecuencia_hz", "first"),
    ).reset_index()


def kvar_capacitor(potencia_kw, fp_actual, fp_objetivo):
    """Potencia del banco de capacitores: Qc = P · (tan φ1 − tan φ2)."""
    if fp_actual <= 0 or fp_actual >= fp_objetivo:
        return 0.0
    return potencia_kw * (math.tan(math.acos(fp_actual)) - math.tan(math.acos(fp_objetivo)))
