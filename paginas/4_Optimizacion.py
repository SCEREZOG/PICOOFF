"""Optimización: pico de demanda con arranque simultáneo frente a escalonado,
y recomendaciones del backend (core/optimizacion.py) con su ahorro estimado."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.contexto import energia_mensual, obtener_contexto, picos_de_demanda
from components.marca import AZUL, CRITICO
from components.tarjetas import banner_escenario, encabezado
from core.database import registrar_escenario
from core.servicio import consultar_historial_optimizaciones, ejecutar_optimizacion
from core.optimizacion import generar_recomendaciones

ctx = obtener_contexto()
config, tot_sim, tot_esc = ctx["config"], ctx["tot_sim"], ctx["tot_esc"]

encabezado("Optimización", "Cuánto baja el pico si las máquinas arrancan escalonadas en lugar de todas a la vez.")
banner_escenario(ctx["escenario"], ctx["ultimo_registro"])

# ---------- Antes y después ----------
pico_sim = tot_sim["corriente_total_a"].max()
pico_esc = tot_esc["corriente_total_a"].max()
kw_sim, kw_esc = picos_de_demanda(ctx)
vmin_sim, vmin_esc = tot_sim["tension_v"].min(), tot_esc["tension_v"].min()
st.markdown("##### Con arranque escalonado")
with st.container(border=True):
    c1, c2, c3, c4 = st.columns(4)
c1.metric("Pico de corriente", f"{pico_esc:,.0f} A",
          f"-{(1 - pico_esc / pico_sim) * 100:.0f} % frente a {pico_sim:,.0f} A", delta_color="inverse")
c2.metric("Demanda máxima", f"{kw_esc:,.0f} kW",
          f"-{(1 - kw_esc / kw_sim) * 100:.0f} % frente a {kw_sim:,.0f} kW", delta_color="inverse")
c3.metric("Tensión mínima", f"{vmin_esc:.0f} V",
          f"+{vmin_esc - vmin_sim:.0f} V frente a {vmin_sim:.0f} V", delta_color="normal")
c4.metric("Demanda que se deja de pagar", f"{kw_sim - kw_esc:,.0f} kW",
          help="Diferencia de demanda máxima; se convierte en Bs con el cargo por demanda.")

fig = go.Figure()
fig.add_scatter(x=tot_sim["t"], y=tot_sim["corriente_total_a"], name="Todos a la vez",
                line=dict(color=CRITICO, width=2))
fig.add_scatter(x=tot_esc["t"], y=tot_esc["corriente_total_a"], name="Escalonado",
                line=dict(color=AZUL, width=2), fill="tozeroy", fillcolor="rgba(37,99,235,.06)")
fig.update_layout(title="Corriente total de la planta al arrancar", xaxis_title="Tiempo (s)",
                  yaxis_title="Corriente (A)", height=420)
fig.add_annotation(x=tot_sim["t"][tot_sim["corriente_total_a"].idxmax()], y=pico_sim,
                   text=f"Pico {pico_sim:,.0f} A", showarrow=True, arrowhead=0, ax=60, ay=-10,
                   font=dict(color=CRITICO, size=12))
st.plotly_chart(fig, width="stretch")
st.caption(f"Propuesta: arrancar las máquinas con {config['retardo_escalonado_s']} s de diferencia, "
           "de la más grande a la más chica o según el proceso.")

# ---------- Recomendaciones del backend ----------
st.subheader("Recomendaciones y ahorro estimado")
tabla, _ = energia_mensual(ctx)
kwh_mes = float(tabla["kwh_mes"].sum())
tarifa_e = config.get("tarifa_energia_bs_kwh")
tarifa_d = config.get("cargo_demanda_bs_kw")
if tarifa_e is None or tarifa_d is None:
    st.info("Faltan la tarifa de energía y el cargo por demanda en data/config.json (Helen). "
            "Mientras tanto el ahorro en Bs sale en cero; los kW y kWh sí son válidos.")

e1, e2 = st.columns(2)
potencia_vacio = e1.number_input("Potencia de motores en vacío (kW)", min_value=0.0, value=0.0, step=1.0,
                                 help="Motores encendidos sin producir. Medir o estimar en planta.")
horas_vacio = e2.number_input("Horas en vacío al mes", min_value=0.0, max_value=744.0, value=0.0, step=1.0)
parametros = {
    "demanda_actual_kw": round(float(kw_sim), 2),
    "energia_actual_kwh": round(kwh_mes, 2),
    "potencia_vacio_kw": potencia_vacio,
    "horas_vacio": horas_vacio,
    "reduccion_demanda_kw": round(float(kw_sim - kw_esc), 2),
    "tarifa_energia_bs_kwh": float(tarifa_e or 0),
    "tarifa_potencia_bs_kw_mes": float(tarifa_d or 0),
}
try:
    resultado = generar_recomendaciones(**parametros)
except ValueError as e:
    st.error(f"No se pudo calcular: {e}")
    st.stop()

columnas = st.columns(len(resultado["recomendaciones"]))
for col, r in zip(columnas, resultado["recomendaciones"]):
    with col.container(border=True):
        st.markdown(f"**{r['estrategia']}**")
        st.metric("Ahorro estimado", f"Bs {r['ahorro_estimado_bs']:,.0f}", help=r["unidad_ahorro"])
        st.markdown(f"Demanda: **{r['demanda_antes_kw']:,.0f} → {r['demanda_despues_kw']:,.0f} kW**  \n"
                    f"Energía: **{r['energia_antes_kwh']:,.0f} → {r['energia_despues_kwh']:,.0f} kWh**")
        st.caption("Supuestos: " + " ".join(r["supuestos"]))
st.caption(resultado["advertencia"])

if st.button("Guardar estas recomendaciones en el historial"):
    escenario_id = registrar_escenario(
        "Optimización: arranque escalonado y vacío", "optimizacion",
        descripcion=f"Pico {kw_sim:.0f} kW → {kw_esc:.0f} kW")
    guardado = ejecutar_optimizacion(escenario_id, parametros)
    st.toast(f"{guardado['cantidad_recomendaciones']} recomendaciones guardadas (escenario #{escenario_id})")

with st.expander("Optimizaciones guardadas"):
    historial = pd.DataFrame(consultar_historial_optimizaciones(limite=100)["optimizaciones"])
    if historial.empty:
        st.caption("Todavía no hay optimizaciones guardadas.")
    else:
        st.dataframe(historial.rename(columns={
            "escenario_id": "Escenario", "estrategia": "Estrategia", "demanda_antes_kw": "kW antes",
            "demanda_despues_kw": "kW después", "energia_antes_kwh": "kWh antes",
            "energia_despues_kwh": "kWh después", "ahorro_estimado_bs": "Ahorro Bs",
            "fecha_hora": "Fecha y hora"}), hide_index=True, width="stretch")
