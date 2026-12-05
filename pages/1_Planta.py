"""Dashboard de planta: estado general, semáforo y tarjeta por máquina."""
import pandas as pd
import streamlit as st

from components.contexto import obtener_contexto
from components.semaforo import estado_planta, semaforo_html
from components.tarjetas import banner_escenario, encabezado, tarjeta_maquina

ctx = obtener_contexto()
maquinas, config, ultimo, hallazgos = ctx["maquinas"], ctx["config"], ctx["ultimo"], ctx["hallazgos"]

encabezado("⚡ Planta")
banner_escenario(ctx["fallas"])

# ---------- Estado general ----------
st.markdown("**Estado de la planta:** " + semaforo_html(estado_planta(hallazgos), tamano=16),
            unsafe_allow_html=True)
p_kw = ultimo["potencia_kw"].sum()
s_kva = ultimo["potencia_kva"].sum()
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Potencia activa", f"{p_kw:,.0f} kW")
c2.metric("Potencia reactiva", f"{ultimo['potencia_kvar'].sum():,.0f} kVAr")
c3.metric("Corriente total", f"{ultimo['corriente_a'].sum():,.0f} A")
c4.metric("Factor de potencia", f"{p_kw / s_kva:.2f}" if s_kva else "—",
          help="De la planta: kW totales / kVA totales")
c5.metric("Tensión", f"{ultimo['tension_v'].iloc[0]:.0f} V")
c6.metric("Frecuencia", f"{ultimo['frecuencia_hz'].iloc[0]:.2f} Hz")

# ---------- Máquinas ----------
st.subheader("Máquinas")
lectura_por_id = ultimo.set_index("maquina")
columnas = st.columns(3)
for i, (_, m) in enumerate(maquinas.iterrows()):
    with columnas[i % 3]:
        tarjeta_maquina(m, lectura_por_id.loc[m["id"]], ctx["fichas"][m["id"]], hallazgos,
                        pagina_monitoreo="pages/2_Monitoreo.py")

# ---------- Ficha técnica ----------
with st.expander("Ficha técnica de las máquinas (datos de ejemplo hasta tener las placas)"):
    fichas = pd.DataFrame([ctx["fichas"][i] for i in maquinas["id"]])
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
