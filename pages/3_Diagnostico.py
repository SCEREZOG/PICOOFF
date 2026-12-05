"""Diagnóstico del escenario activo: problema, causa probable y propuesta."""
import streamlit as st

from components.contexto import obtener_contexto
from components.semaforo import estado_planta, semaforo_html
from components.tarjetas import banner_escenario, encabezado

ctx = obtener_contexto()
hallazgos = ctx["hallazgos"]

encabezado("Diagnóstico")
banner_escenario(ctx["fallas"])
st.markdown("**Estado de la planta:** " + semaforo_html(estado_planta(hallazgos), tamano=16),
            unsafe_allow_html=True)

if not hallazgos:
    st.success("Sin problemas detectados.")
altas = [h for h in hallazgos if h["severidad"] == "Alta"]
otras = [h for h in hallazgos if h["severidad"] != "Alta"]
for h in altas + otras:                       # primero lo crítico
    caja = st.error if h["severidad"] == "Alta" else st.warning
    caja(f"**{h['problema']}** · {h['maquina']} · severidad {h['severidad'].lower()}\n\n"
         f"{h['detalle']}\n\n*Causa probable:* {h['causa']}\n\n*Recomendación:* {h['propuesta']}")
st.caption("Diagnóstico del arranque simultáneo (situación actual). "
           "Todas las alertas quedan guardadas en Alertas e historial.")
