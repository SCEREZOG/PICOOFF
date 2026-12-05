"""PICOFF — Monitoreo y diagnóstico eléctrico de planta.
Ejecutar con:  streamlit run app.py
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.database import (crear_escenario, guardar_alertas, guardar_lecturas,
                           iniciar_bd, leer_historial)
from core.diagnostico import diagnosticar
from core.simulador import ficha, simular_arranque, totales_planta

BASE = Path(__file__).parent
st.set_page_config(page_title="PICOFF", page_icon="⚡", layout="wide")


@st.cache_data
def cargar_datos():
    maquinas = pd.read_csv(BASE / "data" / "maquinas.csv")
    config = json.loads((BASE / "data" / "config.json").read_text(encoding="utf-8"))
    return maquinas, config


def armar_fallas(vacio, sobrecorriente, caida):
    fallas = {}
    if vacio:
        fallas["vacio"] = vacio
    if sobrecorriente:
        fallas["sobrecorriente"] = sobrecorriente
    if caida:
        fallas["caida_tension"] = True
    return fallas


@st.cache_data
def correr(escalonado, vacio, sobrecorriente, caida):
    maquinas, config = cargar_datos()
    fallas = armar_fallas(vacio, sobrecorriente, caida)
    lecturas = simular_arranque(maquinas, config, escalonado=escalonado, fallas=fallas)
    return lecturas, totales_planta(lecturas)


@st.cache_resource
def preparar_bd():
    """Crea las tablas y carga las máquinas una sola vez por servidor."""
    iniciar_bd(cargar_datos()[0])
    return True


def registrar_en_historial(escalonado, fallas, lecturas, hallazgos):
    """Guarda una corrida (escenario + lecturas + alertas) en picooff.db."""
    inicio = datetime.now()
    esc_id = crear_escenario(escalonado, fallas, inicio)
    guardar_lecturas(lecturas, esc_id, inicio)
    guardar_alertas(hallazgos, esc_id, inicio)


maquinas, config = cargar_datos()
preparar_bd()
opciones = [""] + list(maquinas["id"])

# ---------- Barra lateral: el jurado provoca los escenarios ----------
st.sidebar.title("Escenario")
st.sidebar.caption("Datos simulados (gemelo digital). Provoca un problema y mira el diagnóstico.")
vacio = st.sidebar.selectbox("Motor en vacío", opciones, format_func=lambda x: x or "Ninguno")
sobre = st.sidebar.selectbox("Motor con sobrecorriente", opciones, format_func=lambda x: x or "Ninguno")
caida = st.sidebar.checkbox("Caída de tensión en la red")

lect_sim, tot_sim = correr(False, vacio, sobre, caida)     # arranque simultáneo
lect_esc, tot_esc = correr(True, vacio, sobre, caida)      # arranque escalonado
hallazgos = diagnosticar(lect_sim, tot_sim, maquinas, config)
hallazgos_esc = diagnosticar(lect_esc, tot_esc, maquinas, config)

# ---------- Historial: cada escenario nuevo se guarda una sola vez por sesión ----------
# Streamlit vuelve a ejecutar todo el script en cada clic; sin este control
# se guardaría la misma corrida muchas veces.
clave = (vacio, sobre, caida)
guardados = st.session_state.setdefault("escenarios_guardados", set())
if clave not in guardados:
    fallas = armar_fallas(vacio, sobre, caida)
    try:
        registrar_en_historial(False, fallas, lect_sim, hallazgos)
        registrar_en_historial(True, fallas, lect_esc, hallazgos_esc)
        guardados.add(clave)
    except sqlite3.Error as e:
        st.sidebar.warning(f"No se pudo guardar en el historial: {e}")

st.title("⚡ PICOFF")
st.caption("Monitoreo, diagnóstico y ahorro eléctrico para plantas de oleaginosas · datos simulados")

tab_planta, tab_arranque, tab_diag, tab_costos, tab_hist = st.tabs(
    ["Planta", "Arranque: antes y después", "Diagnóstico", "Costos y ahorro", "Historial"])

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

    with st.expander("Ficha técnica de las máquinas (datos de ejemplo hasta tener las placas)"):
        fichas = pd.DataFrame([ficha(m, config) for _, m in maquinas.iterrows()])
        tabla = maquinas.copy()
        tabla["corriente_nominal_a"] = fichas["corriente_nominal_a"].round(1)
        tabla["origen_corriente"] = fichas["corriente_de_placa"].map({True: "placa", False: "calculada"})
        tabla["factor_arranque_efectivo"] = fichas["factor_arranque_efectivo"].round(1)
        st.dataframe(
            tabla[["id", "nombre", "funcion", "area", "potencia_kw", "tension_v", "fases",
                   "frecuencia_hz", "corriente_nominal_a", "origen_corriente", "cos_phi",
                   "eficiencia_pct", "factor_arranque", "tipo_arranque", "factor_arranque_efectivo",
                   "horas_dia", "produccion_kg_h"]]
            .rename(columns={"id": "ID", "nombre": "Máquina", "funcion": "Función", "area": "Área",
                             "potencia_kw": "kW", "tension_v": "V", "fases": "Fases",
                             "frecuencia_hz": "Hz", "corriente_nominal_a": "A nominal",
                             "origen_corriente": "Origen A", "cos_phi": "cos φ",
                             "eficiencia_pct": "η %", "factor_arranque": "Factor arranque",
                             "tipo_arranque": "Tipo arranque",
                             "factor_arranque_efectivo": "Pico efectivo",
                             "horas_dia": "h/día", "produccion_kg_h": "kg/h"}),
            hide_index=True, width="stretch")
        st.caption("Si la placa trae la corriente nominal, anótala en data/maquinas.csv y se usa esa; "
                   "si no, se calcula como P / (√3 · V · cos φ · η).")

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
    dias = config["dias_operacion_mes"]
    # energía de cada máquina con sus propias horas de operación (ficha técnica)
    consumo = ultimo[["maquina", "nombre", "potencia_kw"]].merge(
        maquinas[["id", "horas_dia"]], left_on="maquina", right_on="id")
    sin_horas = consumo[consumo["horas_dia"].isna()]
    if not sin_horas.empty:
        st.warning("Faltan las horas de operación de: " + ", ".join(sin_horas["maquina"])
                   + ". No se cuentan en la energía mensual.")
    consumo["kwh_mes"] = consumo["potencia_kw"] * consumo["horas_dia"].fillna(0) * dias
    kwh_mes = consumo["kwh_mes"].sum()
    c1, c2 = st.columns(2)
    c1.metric("Energía mensual estimada", f"{kwh_mes:,.0f} kWh",
              help=f"Σ kW × h/día de cada máquina × {dias} días")
    if tarifa is None:
        st.info("Falta la tarifa real (Bs/kWh) en data/config.json. Helen la completa con su fuente.")
    else:
        c2.metric("Costo mensual estimado de energía", f"Bs {kwh_mes * tarifa:,.0f}",
                  help=f"{kwh_mes:,.0f} kWh × Bs {tarifa}/kWh")
    st.dataframe(
        consumo[["maquina", "nombre", "potencia_kw", "horas_dia", "kwh_mes"]].round(1)
        .rename(columns={"maquina": "ID", "nombre": "Máquina", "potencia_kw": "kW",
                         "horas_dia": "h/día", "kwh_mes": "kWh/mes"}),
        hide_index=True, width="stretch")
    kvar_total = sum(h.get("kvar", 0) for h in hallazgos)
    if kvar_total:
        st.write(f"Capacitores propuestos: **{kvar_total:.1f} kVAr** en total.")
        if precio_kvar is None:
            st.info("Falta el precio por kVAr del banco de capacitores para calcular la inversión.")
        else:
            st.metric("Inversión en capacitores", f"Bs {kvar_total * precio_kvar:,.0f}")

# ---------- Historial ----------
with tab_hist:
    hist = leer_historial()
    escenarios, alertas = hist["escenarios"], hist["alertas"]
    if escenarios.empty:
        st.info("Todavía no hay escenarios guardados.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Escenarios guardados", len(escenarios))
        c2.metric("Alertas registradas", len(alertas))
        c3.metric("Alertas altas abiertas",
                  int(((alertas["severidad"] == "Alta") & (alertas["estado"] == "abierta")).sum()))

        st.subheader("Alertas")
        f1, f2 = st.columns(2)
        sev = f1.multiselect("Severidad", ["Alta", "Media", "Baja"], default=["Alta", "Media", "Baja"])
        est = f2.multiselect("Estado", ["abierta", "resuelta"], default=["abierta", "resuelta"])
        vista = alertas[alertas["severidad"].isin(sev) & alertas["estado"].isin(est)]
        st.dataframe(
            vista[["fecha_hora", "escenario_nombre", "maquina", "problema", "causa",
                   "recomendacion", "severidad", "estado"]]
            .rename(columns={"fecha_hora": "Fecha y hora", "escenario_nombre": "Escenario",
                             "maquina": "Máquina", "problema": "Problema", "causa": "Causa",
                             "recomendacion": "Recomendación", "severidad": "Severidad",
                             "estado": "Estado"}),
            hide_index=True, width="stretch")

        st.subheader("Escenarios")
        st.dataframe(
            escenarios[["id", "fecha_hora", "nombre", "arranque", "alertas", "origen"]]
            .rename(columns={"id": "N°", "fecha_hora": "Fecha y hora", "nombre": "Escenario",
                             "arranque": "Arranque", "alertas": "Alertas", "origen": "Origen"}),
            hide_index=True, width="stretch")

        elegido = st.selectbox(
            "Ver lecturas de un escenario", escenarios["id"],
            format_func=lambda i: f"#{i} · " + escenarios.loc[escenarios["id"] == i, "nombre"].iloc[0])
        lect_hist = leer_historial(elegido)["lecturas"]
        if not lect_hist.empty:
            por_seg = lect_hist.groupby("fecha_hora").agg(
                corriente_a=("corriente_a", "sum"), potencia_kw=("potencia_kw", "sum"),
                potencia_kvar=("potencia_kvar", "sum")).reset_index()
            c1, c2, c3 = st.columns(3)
            c1.metric("Pico de corriente", f"{por_seg['corriente_a'].max():,.0f} A")
            c2.metric("Pico de potencia", f"{por_seg['potencia_kw'].max():,.0f} kW")
            c3.metric("Pico de reactiva", f"{por_seg['potencia_kvar'].max():,.0f} kVAr")
            fig = go.Figure()
            fig.add_scatter(x=por_seg["fecha_hora"], y=por_seg["corriente_a"],
                            name="Corriente total", line=dict(color="#1677C9"))
            fig.update_layout(title="Corriente total registrada", xaxis_title="Hora",
                              yaxis_title="Amperios", height=380)
            st.plotly_chart(fig, width="stretch")
            st.download_button("Descargar lecturas (CSV)", lect_hist.to_csv(index=False).encode("utf-8"),
                               file_name=f"picooff_escenario_{elegido}.csv", mime="text/csv")
