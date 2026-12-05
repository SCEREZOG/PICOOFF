"""PICOFF — Monitoreo y diagnóstico eléctrico de planta.
Ejecutar con:  streamlit run app.py

app.py es la entrada: arma el contexto (escenario, simulación, diagnóstico,
historial) y la navegación. Cada pantalla vive en pages/.
"""
import streamlit as st

from components.contexto import construir_contexto

st.set_page_config(page_title="PICOFF", page_icon="⚡", layout="wide")

navegacion = st.navigation([
    st.Page("pages/1_Planta.py", title="Planta", icon=":material/factory:", default=True),
    st.Page("pages/2_Monitoreo.py", title="Monitoreo", icon=":material/monitoring:"),
    st.Page("pages/3_Diagnostico.py", title="Diagnóstico", icon=":material/troubleshoot:"),
    st.Page("pages/4_Optimizacion.py", title="Optimización", icon=":material/trending_down:"),
    st.Page("pages/5_Analisis_Economico.py", title="Análisis económico", icon=":material/payments:"),
    st.Page("pages/6_Alertas.py", title="Alertas e historial", icon=":material/notifications:"),
])

construir_contexto()
navegacion.run()
