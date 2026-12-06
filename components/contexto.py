"""Contexto compartido por todas las páginas de PICOFF.

app.py llama a construir_contexto() en cada ejecución: dibuja la barra lateral
(escenario), corre la simulación, diagnostica y guarda en el historial. Las
páginas leen el resultado con obtener_contexto(), sin volver a calcular nada.

Cuando llegue el Arduino (DIP switch), solo cambia de dónde salen las fallas:
hoy de la barra lateral, después de comunicacion.py.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from core.database import iniciar_bd, listar_maquinas, guardar_escenario_simulado
from core.diagnostico import diagnosticar
from core.simulador import ficha, simular_arranque, totales_planta

BASE = Path(__file__).resolve().parent.parent


@st.cache_data
def cargar_datos():
    maquinas = pd.read_csv(BASE / "data" / "maquinas.csv")
    config = json.loads((BASE / "data" / "config.json").read_text(encoding="utf-8"))
    return maquinas, config


def armar_fallas(vacio, sobrecorriente, caida):
    """Diccionario de fallas en el formato que espera simular_arranque()."""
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


def _registrar(escalonado, fallas, lecturas, hallazgos):
    """Guarda una corrida (escenario + lecturas + alertas) en picooff.db."""
    inicio = datetime.now()
    return guardar_escenario_simulado(escalonado, fallas, lecturas, hallazgos, inicio)


def _barra_lateral(maquinas):
    """Controles del escenario. Las claves (key) hacen que la selección se
    mantenga al cambiar de página."""
    # Streamlit borra el estado de un widget al cambiar de página; volver a
    # asignarlo antes de dibujarlo lo conserva (técnica de la documentación).
    for clave in ("esc_vacio", "esc_sobre", "esc_caida"):
        if clave in st.session_state:
            st.session_state[clave] = st.session_state[clave]
    opciones = [""] + list(maquinas["id"])
    st.sidebar.title("Escenario")
    st.sidebar.caption("Datos simulados (gemelo digital). Provoca un problema y mira el diagnóstico.")
    vacio = st.sidebar.selectbox("Motor en vacío", opciones, key="esc_vacio",
                                 format_func=lambda x: x or "Ninguno")
    sobre = st.sidebar.selectbox("Motor con sobrecorriente", opciones, key="esc_sobre",
                                 format_func=lambda x: x or "Ninguno")
    caida = st.sidebar.checkbox("Caída de tensión en la red", key="esc_caida")
    st.sidebar.caption("Origen del escenario: **manual** · DIP switch (Arduino) pendiente")
    return vacio, sobre, caida


def construir_contexto():
    """Corre todo lo necesario para las páginas y lo deja en st.session_state."""
    maquinas, config = cargar_datos()
    preparar_bd()
    maquinas = maquinas.copy()
    persistidas = {m["codigo"]: m for m in listar_maquinas(solo_activas=False)}
    maquinas["limites_diagnostico"] = maquinas["id"].astype(str).map(
        lambda codigo: persistidas.get(codigo, {}).get("limites_diagnostico", {}))
    maquinas["tipo_equipo"] = maquinas["id"].astype(str).map(
        lambda codigo: persistidas.get(codigo, {}).get("tipo_equipo"))
    vacio, sobre, caida = _barra_lateral(maquinas)
    fallas = armar_fallas(vacio, sobre, caida)

    lect_sim, tot_sim = correr(False, vacio, sobre, caida)     # arranque simultáneo
    lect_esc, tot_esc = correr(True, vacio, sobre, caida)      # arranque escalonado
    hallazgos = diagnosticar(lect_sim, tot_sim, maquinas, config)
    hallazgos_esc = diagnosticar(lect_esc, tot_esc, maquinas, config)

    # Streamlit vuelve a ejecutar todo en cada clic: cada escenario se guarda
    # una sola vez por sesión para no duplicar el historial.
    clave = (vacio, sobre, caida)
    guardados = st.session_state.setdefault("escenarios_guardados", set())
    ids_guardados = st.session_state.setdefault("ids_escenarios_guardados", {})
    if clave not in guardados:
        try:
            ids_guardados[clave] = {
                "simultaneo": _registrar(False, fallas, lect_sim, hallazgos),
                "escalonado": _registrar(True, fallas, lect_esc, hallazgos_esc),
            }
            guardados.add(clave)
        except (sqlite3.Error, ValueError) as e:
            st.sidebar.warning(f"No se pudo guardar en el historial: {e}")

    fichas = {m["id"]: ficha(m, config) for _, m in maquinas.iterrows()}
    ctx = {
        "maquinas": maquinas, "config": config, "fallas": fallas, "fichas": fichas,
        "lect_sim": lect_sim, "tot_sim": tot_sim, "lect_esc": lect_esc, "tot_esc": tot_esc,
        "hallazgos": hallazgos, "hallazgos_esc": hallazgos_esc,
        "escenario_ids": ids_guardados.get(clave, {}),
        # último segundo del arranque simultáneo: la planta ya en régimen
        "ultimo": lect_sim[lect_sim["t"] == lect_sim["t"].max()].merge(
            maquinas[["id", "nombre", "area"]], left_on="maquina", right_on="id"),
    }
    st.session_state["ctx"] = ctx
    return ctx


def obtener_contexto():
    """Recupera o reconstruye el contexto compartido."""
    if "ctx" not in st.session_state:
        return construir_contexto()
    return st.session_state["ctx"]
