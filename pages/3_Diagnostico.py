"""Diagnóstico del escenario activo: anomalía, causa probable y recomendación."""
import streamlit as st

from components.contexto import obtener_contexto
from components.semaforo import estado_planta, semaforo_html
from components.tarjetas import banner_escenario, caja_diagnostico, encabezado

ctx = obtener_contexto()
diagnosticos = ctx["diagnosticos"]

encabezado("Diagnóstico")
banner_escenario(ctx["escenario"], ctx["ultimo_registro"])
st.markdown("**Estado de la planta:** " + semaforo_html(estado_planta(diagnosticos), tamano=16),
            unsafe_allow_html=True)

if not diagnosticos:
    st.success("Sin problemas detectados.")
# primero lo crítico y la máquina del escenario
afectada = ctx["escenario"]["maquina"]
orden = sorted(diagnosticos, key=lambda d: (str(d["severidad"]).capitalize() != "Alta",
                                             d["maquina_codigo"] != afectada))
for d in orden:
    caja_diagnostico(d)
st.caption("Diagnósticos preliminares del backend con datos simulados; no certifican fallas. "
           "Las alertas del escenario activado quedan guardadas en Alertas e historial.")
