"""PICOFF — Monitoreo y diagnóstico eléctrico de planta.
Ejecutar con:  streamlit run app.py

app.py es la entrada: aplica la línea gráfica, arma el contexto (escenario,
lecturas, diagnóstico, historial) y la navegación. Cada pantalla vive en paginas/ (no pages/: Streamlit
las cargaría solas sin pasar por app.py al recargar una subpágina).
"""
from pathlib import Path

import streamlit as st

from components.contexto import construir_contexto
from components.tema import aplicar_tema

ICONO = Path(__file__).parent / "marca" / "simbolo.svg"

st.set_page_config(page_title="PICOFF · Apaga los picos", page_icon=str(ICONO), layout="wide")
aplicar_tema()

navegacion = st.navigation([
    st.Page("paginas/1_Planta.py", title="Planta", icon=":material/factory:", default=True),
    st.Page("paginas/2_Monitoreo.py", title="Monitoreo", icon=":material/monitoring:"),
    st.Page("paginas/3_Diagnostico.py", title="Diagnóstico", icon=":material/troubleshoot:"),
    st.Page("paginas/4_Optimizacion.py", title="Optimización", icon=":material/trending_down:"),
    st.Page("paginas/5_Analisis_Economico.py", title="Análisis económico", icon=":material/payments:"),
    st.Page("paginas/6_Alertas.py", title="Alertas", icon=":material/notifications:"),
], position="top")

construir_contexto()
navegacion.run()
