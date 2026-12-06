"""Contexto compartido por todas las páginas de PICOFF.

app.py llama a construir_contexto() en cada ejecución: dibuja la barra lateral
(escenario), pide al backend la lectura y el diagnóstico de cada máquina,
registra el escenario activado y corre la simulación de arranque. Las páginas
leen el resultado con obtener_contexto(), sin volver a calcular nada.

Backend (Noelia): core/simulador.py, core/diagnostico.py, core/servicio.py,
core/database.py. Simulación de arranque segundo a segundo: core/arranque.py.

El escenario sale de la barra lateral (manual) o del DIP switch del Arduino
(core/arduino.py + servicio.ejecutar_analisis_arduino). En los dos casos la
lectura es simulada: el Arduino solo elige el escenario.
"""
import json
import math
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from components.marca import ESLOGAN, logotipo_html
from core.arranque import ficha, simular_arranque, totales_planta
from core.database import actualizar_maquina, iniciar_bd, listar_maquinas, registrar_maquina
from core.diagnostico import analizar_lectura
from core.servicio import ejecutar_analisis, ejecutar_analisis_arduino
from core.simulador import ESCENARIOS, generar_lectura

BASE = Path(__file__).resolve().parent.parent

NOMBRES_ESCENARIO = {
    "normal": "Operación normal",
    "sobrecorriente": "Sobrecorriente",
    "tension_baja": "Tensión baja",
    "frecuencia_baja": "Frecuencia baja",
    "arranque": "Arranque del motor",
}


def nombre_escenario(tipo):
    return NOMBRES_ESCENARIO.get(tipo, tipo.replace("_", " ").capitalize())


@st.cache_data
def cargar_datos():
    maquinas = pd.read_csv(BASE / "data" / "maquinas.csv")
    config = json.loads((BASE / "data" / "config.json").read_text(encoding="utf-8"))
    return maquinas, config


def _limpio(valor):
    """NaN y tipos de numpy → valores que SQLite y el backend aceptan."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return None
    if hasattr(valor, "item"):
        valor = valor.item()
    if isinstance(valor, float) and math.isnan(valor):
        return None
    return valor


def ficha_para_backend(m, config):
    """Una fila de data/maquinas.csv con los nombres de columna del backend.
    La corriente nominal se calcula si la placa no la trae (el backend la exige)."""
    f = ficha(m, config)
    datos = {
        "codigo": m["id"], "nombre": m["nombre"], "area": m["area"], "funcion": m.get("funcion"),
        "potencia_kw": m["potencia_kw"], "tension_nominal_v": f["tension_v"], "fases": f["fases"],
        "frecuencia_nominal_hz": f["frecuencia_hz"],
        "corriente_nominal_a": round(f["corriente_nominal_a"], 2),
        "factor_potencia": m["cos_phi"], "eficiencia_pct": m.get("eficiencia_pct"),
        "tipo_arranque": f["tipo_arranque"], "horario_inicio": m.get("horario_inicio"),
        "horario_fin": m.get("horario_fin"), "produccion_kg_h": m.get("produccion_kg_h"),
        "potencia_entrada_kw": round(m["potencia_kw"] / f["eficiencia"], 2),
        # rango alrededor del pico efectivo de la ficha
        "factor_arranque_min": round(max(1.0, f["factor_arranque_efectivo"] - 1), 2),
        "factor_arranque_max": round(f["factor_arranque_efectivo"] + 1, 2),
    }
    return {k: _limpio(v) for k, v in datos.items()}


@st.cache_resource
def preparar_bd():
    """Crea las tablas del backend y deja las máquinas igual que data/maquinas.csv
    (las registra o actualiza por código). Una vez por servidor."""
    maquinas, config = cargar_datos()
    iniciar_bd()
    existentes = {m["codigo"]: m["id"] for m in listar_maquinas(solo_activas=False)}
    for _, m in maquinas.iterrows():
        datos = ficha_para_backend(m, config)
        if datos["codigo"] in existentes:
            actualizar_maquina(existentes[datos["codigo"]], datos)
        else:
            registrar_maquina(datos)
    return True


def maquinas_backend(maquinas):
    """Máquinas activas del backend, en el orden de data/maquinas.csv."""
    por_codigo = {m["codigo"]: m for m in listar_maquinas(solo_activas=True)}
    return [por_codigo[c] for c in maquinas["id"] if c in por_codigo]


@st.cache_data
def analizar_planta(tipo, afectada):
    """Lectura y diagnóstico de cada máquina: la afectada en el escenario elegido,
    el resto en operación normal. No guarda nada (solo calcula)."""
    maquinas, _ = cargar_datos()
    resultado = {}
    for maq in maquinas_backend(maquinas):
        tipo_m = tipo if maq["codigo"] == afectada else "normal"
        lectura = generar_lectura(maq, tipo_m, duracion_h=1.0)
        diagnosticos = [
            {**d, "maquina_codigo": maq["codigo"], "maquina": maq["nombre"]}
            for d in analizar_lectura(maq, lectura)
        ]
        resultado[maq["codigo"]] = {"maquina": maq, "tipo": tipo_m, "lectura": lectura,
                                    "diagnosticos": diagnosticos}
    return resultado


def fallas_de_arranque(tipo, afectada):
    """Traduce el escenario del backend a las fallas de la simulación de arranque."""
    if tipo == "sobrecorriente":
        return {"sobrecorriente": afectada}
    if tipo == "tension_baja":
        return {"caida_tension": True}
    return {}


@st.cache_data
def correr_arranque(escalonado, tipo, afectada):
    maquinas, config = cargar_datos()
    lecturas = simular_arranque(maquinas, config, escalonado=escalonado,
                                fallas=fallas_de_arranque(tipo, afectada))
    return lecturas, totales_planta(lecturas)


ORIGENES = {"manual": "Manual", "arduino": "DIP switch (Arduino)"}


def _arduino():
    """Conexión con el Arduino de esta sesión (o None)."""
    a = st.session_state.get("arduino")
    return a if a is not None and a.conectado else None


def _conectar_arduino(puerto):
    from core.arduino import ArduinoPICOFF      # importa pyserial solo si se usa
    desconectar_arduino()
    arduino = ArduinoPICOFF(puerto=puerto.strip())
    with st.spinner(f"Conectando con el Arduino en {puerto}…"):
        arduino.conectar()                      # espera 4 s el reinicio de la placa
    st.session_state["arduino"] = arduino


def desconectar_arduino():
    a = st.session_state.pop("arduino", None)
    if a is not None:
        a.cerrar()


@st.fragment(run_every="2s")
def _escuchar_arduino(por_id):
    """Cada 2 s revisa si el DIP switch cambió. Si cambió, el backend analiza y
    guarda la máquina afectada (ejecutar_analisis_arduino) y se redibuja todo."""
    arduino = _arduino()
    if arduino is None:
        return
    afectada = st.session_state.get("esc_maquina")
    try:
        resultado = ejecutar_analisis_arduino(arduino, int(por_id[afectada]), duracion_h=1.0)
    except (ConnectionError, OSError, ValueError, sqlite3.Error) as e:
        desconectar_arduino()
        st.session_state["arduino_error"] = f"Arduino desconectado por un error: {e}"
        st.rerun()
    if resultado.get("estado") == "sin_seleccion_nueva":
        return
    tipo = resultado["escenario"]["tipo"]
    st.session_state["arduino_tipo"] = tipo
    st.session_state["arduino_codigo"] = resultado["escenario"]["codigo_arduino"]
    if tipo != "normal":
        st.session_state.setdefault("escenarios_registrados", {})[(tipo, afectada)] = resultado
        st.session_state["ultimo_registro"] = resultado
    st.rerun()


def _barra_lateral(maquinas):
    """Controles del escenario. Las claves (key) hacen que la selección se
    mantenga al cambiar de página."""
    # Streamlit borra el estado de un widget al cambiar de página; volver a
    # asignarlo antes de dibujarlo lo conserva (técnica de la documentación).
    for clave in ("esc_origen", "esc_tipo", "esc_maquina", "esc_puerto"):
        if clave in st.session_state:
            st.session_state[clave] = st.session_state[clave]
    nombres = dict(zip(maquinas["id"], maquinas["nombre"]))
    sb = st.sidebar
    sb.markdown(
        logotipo_html(oscuro=True, tamano=30) + f'<div class="pc-eslogan">{ESLOGAN}</div>',
        unsafe_allow_html=True)
    sb.divider()
    sb.subheader("Escenario")
    origen = sb.radio("Origen del escenario", list(ORIGENES), key="esc_origen",
                      format_func=ORIGENES.get, horizontal=True)

    if origen == "arduino":
        st.session_state.setdefault("esc_puerto", "COM3")
        puerto = sb.text_input("Puerto", key="esc_puerto",
                               help="Administrador de dispositivos → Puertos (COM y LPT).")
        conectado = _arduino() is not None
        if sb.button("Desconectar" if conectado else "Conectar", width="stretch",
                     type="secondary" if conectado else "primary"):
            if conectado:
                desconectar_arduino()
            else:
                try:
                    _conectar_arduino(puerto)
                    st.session_state.pop("arduino_error", None)
                except ConnectionError:
                    st.session_state["arduino_error"] = (
                        f"No se encontró el Arduino en {puerto}. Revisa el cable USB y que el "
                        "puerto sea el que muestra el Administrador de dispositivos.")
            st.rerun()
        if st.session_state.get("arduino_error"):
            sb.error(st.session_state["arduino_error"])
        if _arduino() is not None:
            codigo = st.session_state.get("arduino_codigo")
            sb.success(f"Conectado en {puerto}"
                       + (f" · código DIP {codigo}" if codigo else " · esperando el DIP switch"))
        # el escenario lo manda el DIP switch; el selector solo lo muestra
        st.session_state["esc_tipo"] = st.session_state.get("arduino_tipo", "normal")
    else:
        desconectar_arduino()

    tipo = sb.selectbox("Escenario", list(ESCENARIOS), key="esc_tipo",
                        format_func=nombre_escenario, disabled=origen == "arduino")
    afectada = sb.selectbox("Máquina afectada", list(maquinas["id"]), key="esc_maquina",
                            format_func=lambda c: f"{c} · {nombres[c]}",
                            disabled=tipo == "normal" and origen == "manual")
    sb.caption("Lecturas simuladas: el escenario elige qué anomalía simular, no mide la planta.")
    return origen, tipo, (None if tipo == "normal" else afectada)


def _registrar(tipo, afectada, por_codigo, codigo_arduino=None):
    """Guarda en la base (con el servicio del backend) cada escenario activado,
    una sola vez por sesión: Streamlit vuelve a ejecutar todo en cada clic."""
    if afectada is None:
        return
    clave = (tipo, afectada)
    registrados = st.session_state.setdefault("escenarios_registrados", {})
    if clave in registrados:
        return
    try:
        resultado = ejecutar_analisis(int(por_codigo[afectada]["id"]), tipo, 1.0,
                                      codigo_arduino=codigo_arduino)
        registrados[clave] = resultado
        st.session_state["ultimo_registro"] = resultado
    except (sqlite3.Error, ValueError) as e:
        st.sidebar.warning(f"No se pudo guardar el escenario: {e}")


def construir_contexto():
    """Corre todo lo necesario para las páginas y lo deja en st.session_state."""
    maquinas, config = cargar_datos()
    preparar_bd()
    origen, tipo, afectada = _barra_lateral(maquinas)

    analisis = analizar_planta(tipo, afectada)
    por_codigo = {c: a["maquina"] for c, a in analisis.items()}
    if origen == "arduino" and _arduino() is not None:
        with st.sidebar:
            _escuchar_arduino({c: m["id"] for c, m in por_codigo.items()})
    # el DIP switch ya registró su cambio; esto cubre el cambio de máquina afectada
    _registrar(tipo, afectada, por_codigo,
               st.session_state.get("arduino_codigo") if origen == "arduino" else None)

    lect_sim, tot_sim = correr_arranque(False, tipo, afectada)    # todas a la vez
    lect_esc, tot_esc = correr_arranque(True, tipo, afectada)     # escalonado

    ctx = {
        "maquinas": maquinas, "config": config,
        "escenario": {"tipo": tipo, "nombre": nombre_escenario(tipo), "maquina": afectada,
                      "origen": origen, "codigo_arduino": st.session_state.get("arduino_codigo")
                      if origen == "arduino" else None},
        "analisis": analisis,
        "diagnosticos": [d for a in analisis.values() for d in a["diagnosticos"]],
        "fichas": {m["id"]: ficha(m, config) for _, m in maquinas.iterrows()},
        "lect_sim": lect_sim, "tot_sim": tot_sim, "lect_esc": lect_esc, "tot_esc": tot_esc,
        "ultimo_registro": st.session_state.get("escenarios_registrados", {}).get((tipo, afectada)),
    }
    st.session_state["ctx"] = ctx
    return ctx


def energia_mensual(ctx):
    """kWh al mes de cada máquina: kW de su lectura × h/día de la ficha × días del mes.
    Devuelve la tabla y la lista de máquinas sin horas de operación."""
    dias = ctx["config"]["dias_operacion_mes"]
    filas = []
    for codigo, a in ctx["analisis"].items():
        horas = ctx["fichas"][codigo]["horas_dia"]
        horas = None if horas is None or pd.isna(horas) else float(horas)
        kw = a["lectura"]["potencia_activa_kw"]
        filas.append({"codigo": codigo, "nombre": a["maquina"]["nombre"], "kw": kw,
                      "horas_dia": horas, "kwh_mes": kw * (horas or 0) * dias})
    tabla = pd.DataFrame(filas)
    return tabla, list(tabla.loc[tabla["horas_dia"].isna(), "codigo"])


def picos_de_demanda(ctx):
    """Pico de potencia (kW) con arranque simultáneo y escalonado."""
    return ctx["tot_sim"]["potencia_total_kw"].max(), ctx["tot_esc"]["potencia_total_kw"].max()


def obtener_contexto():
    """Lo que calculó app.py en esta ejecución."""
    return st.session_state["ctx"]
