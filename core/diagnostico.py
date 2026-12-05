"""Diagnóstico por reglas: mira las lecturas, dice qué problema hay,
por qué probablemente ocurre y qué se propone. Reglas transparentes y configurables."""
import math

from core.simulador import corriente_nominal


def kvar_capacitor(potencia_kw, fp_actual, fp_objetivo):
    """Potencia del banco de capacitores: Qc = P · (tan φ1 − tan φ2)."""
    if fp_actual <= 0 or fp_actual >= fp_objetivo:
        return 0.0
    return potencia_kw * (math.tan(math.acos(fp_actual)) - math.tan(math.acos(fp_objetivo)))


def diagnosticar(lecturas, totales, maquinas, config):
    """Devuelve una lista de hallazgos: máquina, problema, causa probable, propuesta, severidad."""
    hallazgos = []
    vn = config["tension_nominal_v"]
    fn = config["frecuencia_nominal_hz"]
    estable = lecturas[lecturas["t"] >= lecturas["t"].max() - 30]   # últimos 30 s, ya sin arranques

    # 1) Pico de corriente por arranques simultáneos
    i_regimen = totales["corriente_total_a"].tail(30).mean()
    i_pico = totales["corriente_total_a"].max()
    if i_regimen > 0 and i_pico / i_regimen > 2.5:
        hallazgos.append({
            "maquina": "Planta", "problema": "Pico de corriente al arrancar",
            "detalle": f"Pico de {i_pico:,.0f} A, {i_pico / i_regimen:.1f} veces la corriente normal",
            "causa": "Varios motores arrancan al mismo tiempo",
            "propuesta": "Arranque escalonado; en motores grandes, arrancador suave o variador de frecuencia",
            "severidad": "Alta",
        })

    # 2) Caída de tensión
    v_min = totales["tension_v"].min()
    if v_min < vn * (1 - config["tolerancia_tension"]):
        hallazgos.append({
            "maquina": "Planta", "problema": "Tensión fuera de rango",
            "detalle": f"Mínimo de {v_min:.0f} V (nominal {vn} V)",
            "causa": "Arranques simultáneos, cables subdimensionados o problema de la red",
            "propuesta": "Escalonar arranques, revisar conductores y transformador, registrar para reclamo",
            "severidad": "Alta",
        })

    # 3) Frecuencia fuera de rango
    f = totales["frecuencia_hz"]
    if ((f - fn).abs() > config["tolerancia_frecuencia_hz"]).any():
        hallazgos.append({
            "maquina": "Planta", "problema": "Frecuencia inestable",
            "detalle": f"Entre {f.min():.2f} y {f.max():.2f} Hz",
            "causa": "Perturbación en la red de distribución",
            "propuesta": "Registrar eventos como evidencia y proteger equipos sensibles",
            "severidad": "Media",
        })

    # 4) Por máquina: factor de potencia bajo y sobrecorriente
    for _, m in maquinas.iterrows():
        d = estable[estable["maquina"] == m["id"]]
        if d.empty or d["corriente_a"].mean() == 0:
            continue
        fp = d["cos_phi"].mean()
        p = d["potencia_kw"].mean()
        if fp < config["fp_minimo"]:
            q = kvar_capacitor(p, fp, config["fp_objetivo"])
            hallazgos.append({
                "maquina": f"{m['id']} {m['nombre']}", "problema": "Factor de potencia bajo",
                "detalle": f"cos φ = {fp:.2f} (mínimo {config['fp_minimo']})",
                "causa": "Carga inductiva; si es muy bajo, motor en vacío o sobredimensionado",
                "propuesta": f"Banco de capacitores de {q:.1f} kVAr para llegar a {config['fp_objetivo']}",
                "severidad": "Media" if fp > 0.6 else "Alta",
                "kvar": q,
            })
        i_nom = corriente_nominal(m["potencia_kw"], vn, m["cos_phi"])
        i_med = d["corriente_a"].mean()
        if i_med > i_nom * 1.15:
            hallazgos.append({
                "maquina": f"{m['id']} {m['nombre']}", "problema": "Sobrecorriente",
                "detalle": f"{i_med:.0f} A frente a {i_nom:.0f} A nominales",
                "causa": "Posible falla mecánica: rodamientos, desalineación o sobrecarga",
                "propuesta": "Mantenimiento preventivo antes de que falle el motor",
                "severidad": "Alta",
            })
    return hallazgos
