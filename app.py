"""PICOFF — Monitoreo y diagnóstico eléctrico de planta.
Ejecutar con:  streamlit run app.py
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.diagnostico import diagnosticar
from core.simulador import simular_arranque, totales_planta

BASE = Path(__file__).parent
st.set_page_config(page_title="PICOFF", page_icon="⚡", layout="wide")


@st.cache_data
def cargar_datos():
    maquinas = pd.read_csv(BASE / "data" / "maquinas.csv")
    config = json.loads((BASE / "data" / "config.json").read_text(encoding="utf-8"))
    return maquinas, config


@st.cache_data
def correr(escalonado, vacio, sobrecorriente, caida):
    maquinas, config = cargar_datos()
    fallas = {}
    if vacio:
        fallas["vacio"] = vacio
    if sobrecorriente:
        fallas["sobrecorriente"] = sobrecorriente
    if caida:
        fallas["caida_tension"] = True
    lecturas = simular_arranque(maquinas, config, escalonado=escalonado, fallas=fallas)
    return lecturas, totales_planta(lecturas)


maquinas, config = cargar_datos()
opciones = [""] + list(maquinas["id"])

# ---------- Barra lateral: el jurado provoca los escenarios ----------
st.sidebar.title("Escenario")
st.sidebar.caption("Datos simulados (gemelo digital). Provoca un problema y mira el diagnóstico.")
vacio = st.sidebar.selectbox("Motor en vacío", opciones, format_func=lambda x: x or "Ninguno")
sobre = st.sidebar.selectbox("Motor con sobrecorriente", opciones, format_func=lambda x: x or "Ninguno")
caida = st.sidebar.checkbox("Caída de tensión en la red")

lect_sim, tot_sim = correr(False, vacio, sobre, caida)     # arranque simultáneo
lect_esc, tot_esc = correr(True, vacio, sobre, caida)      # arranque escalonado

st.title("⚡ PICOFF")
st.caption("Monitoreo, diagnóstico y ahorro eléctrico para plantas de oleaginosas · datos simulados")

tab_planta, tab_arranque, tab_diag, tab_costos = st.tabs(
    ["Planta", "Arranque: antes y después", "Diagnóstico", "Costos y ahorro"])

# ---------- Planta ----------
with tab_planta:
    ultimo = lect_sim[lect_sim["t"] == lect_sim["t"].max()].merge(
        maquinas[["id", "nombre", "area"]], left_on="maquina", right_on="id")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Potencia total", f"{ultimo['potencia_kw'].sum():,.0f} kW")
    c2.metric("Corriente total", f"{ultimo['corriente_a'].sum():,.0f} A")
    c3.metric("Tensión", f"{ultimo['tension_v'].iloc[0]:.0f} V")
    c4.metric("Frecuencia", f"{ultimo['frecuencia_hz'].iloc[0]:.2f} Hz")
    st.dataframe(
        ultimo[["maquina", "nombre", "area", "tension_v", "corriente_a", "potencia_kw", "cos_phi"]]
        .rename(columns={"maquina": "ID", "nombre": "Máquina", "area": "Área", "tension_v": "V",
                         "corriente_a": "A", "potencia_kw": "kW", "cos_phi": "cos φ"}),
        hide_index=True, width="stretch")

# ---------- Arranque antes y después ----------
with tab_arranque:
    pico_sim = tot_sim["corriente_total_a"].max()
    pico_esc = tot_esc["corriente_total_a"].max()
    vmin_sim = tot_sim["tension_v"].min()
    vmin_esc = tot_esc["tension_v"].min()
    c1, c2, c3 = st.columns(3)
    c1.metric("Pico de corriente, simultáneo", f"{pico_sim:,.0f} A")
    c2.metric("Pico de corriente, escalonado", f"{pico_esc:,.0f} A",
              f"-{(1 - pico_esc / pico_sim) * 100:.0f} %", delta_color="inverse")
    c3.metric("Tensión mínima (sim. → esc.)", f"{vmin_sim:.0f} V → {vmin_esc:.0f} V")

    fig = go.Figure()
    fig.add_scatter(x=tot_sim["t"], y=tot_sim["corriente_total_a"], name="Todos a la vez",
                    line=dict(color="#A61E1E"))
    fig.add_scatter(x=tot_esc["t"], y=tot_esc["corriente_total_a"], name="Escalonado",
                    line=dict(color="#1677C9"))
    fig.update_layout(title="Corriente total de la planta al arrancar", xaxis_title="Segundos",
                      yaxis_title="Amperios", height=420, legend=dict(orientation="h"))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Propuesta: arrancar las máquinas con {config['retardo_escalonado_s']} s de diferencia, "
               "de la más grande a la más chica o según el proceso.")

# ---------- Diagnóstico ----------
with tab_diag:
    hallazgos = diagnosticar(lect_sim, tot_sim, maquinas, config)
    if not hallazgos:
        st.success("Sin problemas detectados.")
    for h in hallazgos:
        caja = st.error if h["severidad"] == "Alta" else st.warning
        caja(f"**{h['problema']}** · {h['maquina']}\n\n"
             f"{h['detalle']}\n\n*Causa probable:* {h['causa']}\n\n*Propuesta:* {h['propuesta']}")

# ---------- Costos ----------
with tab_costos:
    tarifa = config["tarifa_energia_bs_kwh"]
    precio_kvar = config["costo_capacitor_bs_kvar"]
    horas = config["horas_operacion_mes"]
    kw_planta = ultimo["potencia_kw"].sum()
    if tarifa is None:
        st.info("Falta la tarifa real (Bs/kWh) en data/config.json. Helen la completa con su fuente.")
    else:
        st.metric("Costo mensual estimado de energía", f"Bs {kw_planta * horas * tarifa:,.0f}",
                  help=f"{kw_planta:.0f} kW × {horas} h × Bs {tarifa}/kWh")
    kvar_total = sum(h.get("kvar", 0) for h in hallazgos)
    if kvar_total:
        st.write(f"Capacitores propuestos: **{kvar_total:.1f} kVAr** en total.")
        if precio_kvar is None:
            st.info("Falta el precio por kVAr del banco de capacitores para calcular la inversión.")
        else:
            st.metric("Inversión en capacitores", f"Bs {kvar_total * precio_kvar:,.0f}")
