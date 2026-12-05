"""Optimización: pico de corriente con arranque simultáneo frente a escalonado."""
import plotly.graph_objects as go
import streamlit as st

from components.contexto import obtener_contexto
from components.tarjetas import banner_escenario, encabezado

ctx = obtener_contexto()
config, tot_sim, tot_esc = ctx["config"], ctx["tot_sim"], ctx["tot_esc"]

encabezado("Optimización del arranque")
banner_escenario(ctx["fallas"])

pico_sim = tot_sim["corriente_total_a"].max()
pico_esc = tot_esc["corriente_total_a"].max()
kw_sim = tot_sim["potencia_total_kw"].max()
kw_esc = tot_esc["potencia_total_kw"].max()
vmin_sim = tot_sim["tension_v"].min()
vmin_esc = tot_esc["tension_v"].min()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Pico de corriente, simultáneo", f"{pico_sim:,.0f} A")
c2.metric("Pico de corriente, escalonado", f"{pico_esc:,.0f} A",
          f"-{(1 - pico_esc / pico_sim) * 100:.0f} %", delta_color="inverse")
c3.metric("Pico de demanda (sim. → esc.)", f"{kw_sim:,.0f} kW → {kw_esc:,.0f} kW",
          f"-{(1 - kw_esc / kw_sim) * 100:.0f} %", delta_color="inverse")
c4.metric("Tensión mínima (sim. → esc.)", f"{vmin_sim:.0f} V → {vmin_esc:.0f} V")

fig = go.Figure()
fig.add_scatter(x=tot_sim["t"], y=tot_sim["corriente_total_a"], name="Todos a la vez",
                line=dict(color="#A61E1E"))
fig.add_scatter(x=tot_esc["t"], y=tot_esc["corriente_total_a"], name="Escalonado",
                line=dict(color="#1677C9"))
fig.update_layout(title="Corriente total de la planta al arrancar", xaxis_title="Tiempo (s)",
                  yaxis_title="Corriente (A)", height=420, legend=dict(orientation="h"))
st.plotly_chart(fig, width="stretch")
st.caption(f"Propuesta: arrancar las máquinas con {config['retardo_escalonado_s']} s de diferencia, "
           "de la más grande a la más chica o según el proceso.")
