"""Dashboard de planta: estado general, semáforo y tarjeta por máquina."""
import pandas as pd
import streamlit as st

from components.contexto import obtener_contexto
from components.semaforo import estado_planta, semaforo_html
from components.tarjetas import banner_escenario, encabezado, tarjeta_maquina

ctx = obtener_contexto()
analisis, diagnosticos = ctx["analisis"], ctx["diagnosticos"]

encabezado("⚡ Planta")
banner_escenario(ctx["escenario"], ctx["ultimo_registro"])

# ---------- Estado general ----------
st.markdown("**Estado de la planta:** " + semaforo_html(estado_planta(diagnosticos), tamano=16),
            unsafe_allow_html=True)
lecturas = pd.DataFrame([a["lectura"] for a in analisis.values()])
p_kw = lecturas["potencia_activa_kw"].sum()
s_kva = lecturas["potencia_aparente_kva"].sum()
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Potencia activa", f"{p_kw:,.0f} kW")
c2.metric("Potencia reactiva", f"{lecturas['potencia_reactiva_kvar'].sum():,.0f} kVAr")
c3.metric("Corriente total", f"{lecturas['corriente_a'].sum():,.0f} A")
c4.metric("Factor de potencia", f"{p_kw / s_kva:.2f}" if s_kva else "—",
          help="De la planta: kW totales / kVA totales")
c5.metric("Tensión mínima", f"{lecturas['tension_v'].min():.0f} V")
c6.metric("Frecuencia mínima", f"{lecturas['frecuencia_hz'].min():.2f} Hz")

# ---------- Máquinas ----------
st.subheader("Máquinas")
columnas = st.columns(3)
for i, (codigo, a) in enumerate(analisis.items()):
    with columnas[i % 3]:
        tarjeta_maquina(a["maquina"], a["lectura"], diagnosticos,
                        pagina_monitoreo="pages/2_Monitoreo.py")

# ---------- Ficha técnica ----------
with st.expander("Ficha técnica registrada en el backend (datos de ejemplo hasta tener las placas)"):
    ficha = pd.DataFrame([a["maquina"] for a in analisis.values()])
    st.dataframe(
        ficha[["codigo", "nombre", "funcion", "area", "potencia_kw", "potencia_entrada_kw",
               "tension_nominal_v", "fases", "frecuencia_nominal_hz", "corriente_nominal_a",
               "factor_potencia", "eficiencia_pct", "tipo_arranque", "factor_arranque_min",
               "factor_arranque_max", "produccion_kg_h"]]
        .rename(columns={"codigo": "ID", "nombre": "Máquina", "funcion": "Función", "area": "Área",
                         "potencia_kw": "kW placa", "potencia_entrada_kw": "kW de red",
                         "tension_nominal_v": "V", "fases": "Fases", "frecuencia_nominal_hz": "Hz",
                         "corriente_nominal_a": "A nominal", "factor_potencia": "cos φ",
                         "eficiencia_pct": "η %", "tipo_arranque": "Tipo arranque",
                         "factor_arranque_min": "Arranque mín. (× In)",
                         "factor_arranque_max": "Arranque máx. (× In)", "produccion_kg_h": "kg/h"}),
        hide_index=True, width="stretch")
    st.caption("Se carga desde data/maquinas.csv. Si la placa no trae la corriente nominal, "
               "se calcula como P / (√3 · V · cos φ · η).")
