"""Diagnóstico del escenario activo: anomalía, causa probable y recomendación."""
import streamlit as st

from components.contexto import obtener_contexto
from components.semaforo import estado_planta
from components.tarjetas import banner_escenario, caja_diagnostico, encabezado

ctx = obtener_contexto()
diagnosticos = ctx["diagnosticos"]

encabezado("Diagnóstico", "Cada anomalía con su causa probable y la acción recomendada.",
           estado=estado_planta(diagnosticos))
banner_escenario(ctx["escenario"], ctx["ultimo_registro"])

criticos = sum(str(d["severidad"]).capitalize() == "Alta" for d in diagnosticos)
with st.container(border=True):
    c1, c2, c3 = st.columns(3)
c1.metric("Anomalías detectadas", len(diagnosticos))
c2.metric("Críticas", criticos)
c3.metric("Máquinas afectadas", len({d["maquina_codigo"] for d in diagnosticos}))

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
