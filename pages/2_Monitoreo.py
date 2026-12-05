"""Monitoreo individual: lectura actual del backend con medidores (tensión,
corriente, frecuencia, factor de potencia), curvas del arranque y el
historial de lecturas guardadas de la máquina."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from components.contexto import nombre_escenario, obtener_contexto
from components.semaforo import COLORES, estado_maquina, hallazgos_de_maquina, semaforo_html
from components.tarjetas import banner_escenario, caja_diagnostico, encabezado
from core.database import consultar_historial

# Mismos límites que usa por defecto core/diagnostico.analizar_lectura().
VERDE, AMARILLO, ROJO = "rgba(46,157,87,.25)", "rgba(224,168,0,.30)", "rgba(198,40,40,.25)"

ctx = obtener_contexto()
analisis, config, diagnosticos = ctx["analisis"], ctx["config"], ctx["diagnosticos"]
nombres = {c: a["maquina"]["nombre"] for c, a in analisis.items()}

encabezado("Monitoreo por máquina")
banner_escenario(ctx["escenario"], ctx["ultimo_registro"])

codigo = st.selectbox("Máquina", list(analisis), key="maquina_monitoreo",
                      format_func=lambda c: f"{c} · {nombres[c]}")
a = analisis[codigo]
maq, lec = a["maquina"], a["lectura"]
vn, inom = maq["tension_nominal_v"], maq["corriente_nominal_a"]
fn = maq["frecuencia_nominal_hz"]

# ---------- Estado y valores actuales ----------
st.markdown(f"### {codigo} · {maq['nombre']} &nbsp; "
            + semaforo_html(estado_maquina(codigo, diagnosticos), tamano=16), unsafe_allow_html=True)
st.caption(f"{maq['funcion'] or ''} · {maq['area']} · {maq['potencia_kw']:g} kW · {vn:.0f} V · "
           f"{maq['fases']} fases · arranque {maq['tipo_arranque']} · "
           f"escenario: {nombre_escenario(a['tipo']).lower()}")


def medidor(titulo, valor, unidad, rango, tramos, referencia):
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta", value=valor,
        number={"suffix": f" {unidad}", "valueformat": ".2f" if unidad in ("", "Hz") else ".1f"},
        delta={"reference": referencia, "valueformat": ".2f"},
        title={"text": titulo, "font": {"size": 15}},
        gauge={"axis": {"range": rango}, "bar": {"color": "#0B2545", "thickness": 0.25},
               "steps": [{"range": r, "color": c} for r, c in tramos],
               "threshold": {"line": {"color": "#1677C9", "width": 3}, "value": referencia}}))
    fig.update_layout(height=210, margin=dict(t=50, b=10, l=25, r=25))
    return fig


g = st.columns(4)
g[0].plotly_chart(medidor("Tensión", lec["tension_v"], "V", [0.7 * vn, 1.2 * vn],
                          [([0.7 * vn, 0.85 * vn], ROJO), ([0.85 * vn, 0.9 * vn], AMARILLO),
                           ([0.9 * vn, 1.1 * vn], VERDE), ([1.1 * vn, 1.15 * vn], AMARILLO),
                           ([1.15 * vn, 1.2 * vn], ROJO)], vn), width="stretch")
g[1].plotly_chart(medidor("Corriente", lec["corriente_a"], "A", [0, 1.6 * inom],
                          [([0, inom], VERDE), ([inom, 1.2 * inom], AMARILLO),
                           ([1.2 * inom, 1.6 * inom], ROJO)], inom), width="stretch")
g[2].plotly_chart(medidor("Frecuencia", lec["frecuencia_hz"], "Hz", [fn - 4, fn + 4],
                          [([fn - 4, fn - 2], ROJO), ([fn - 2, fn - 1], AMARILLO), ([fn - 1, fn + 1], VERDE),
                           ([fn + 1, fn + 2], AMARILLO), ([fn + 2, fn + 4], ROJO)], fn), width="stretch")
g[3].plotly_chart(medidor("Factor de potencia", lec["factor_potencia"], "", [0, 1],
                          [([0, 0.7], ROJO), ([0.7, 0.85], AMARILLO), ([0.85, 1], VERDE)],
                          maq["factor_potencia"]), width="stretch")
st.caption("Aguja azul: valor nominal de la máquina. Zonas: verde normal, amarilla atención, roja crítica "
           "(los mismos límites que usa el diagnóstico).")

k = st.columns(5)
k[0].metric("Potencia activa", f"{lec['potencia_activa_kw']:.1f} kW")
k[1].metric("Potencia aparente", f"{lec['potencia_aparente_kva']:.1f} kVA")
k[2].metric("Potencia reactiva", f"{lec['potencia_reactiva_kvar']:.1f} kVAr")
k[3].metric("Energía", f"{lec['energia_kwh']:.1f} kWh", help="En 1 hora de operación")
k[4].metric("Carga", f"{lec['corriente_a'] / inom * 100:.0f} %", help="Corriente / corriente nominal")
if lec.get("corriente_arranque_a"):
    st.info(f"Corriente de arranque estimada: **{lec['corriente_arranque_a']:.0f} A** "
            f"({lec['corriente_arranque_a'] / inom:.1f} veces la nominal).")
for adv in lec.get("advertencias", []):
    st.caption(f"⚠️ {adv}")

# ---------- Problemas de esta máquina ----------
st.subheader("Problemas detectados")
problemas = hallazgos_de_maquina(codigo, diagnosticos)
if not problemas:
    st.success("Sin problemas en esta máquina.")
for d in problemas:
    caja_diagnostico(d, con_maquina=False)

# ---------- Curvas del arranque ----------
st.subheader("Arranque de la planta: esta máquina segundo a segundo")
modo = st.radio("Arranque", ["Simultáneo", "Escalonado"], horizontal=True, key="modo_monitoreo")
lecturas = ctx["lect_sim"] if modo == "Simultáneo" else ctx["lect_esc"]
d = lecturas[lecturas["maquina"] == codigo]
f = ctx["fichas"][codigo]
tol = config["tolerancia_tension"]
fig = make_subplots(rows=2, cols=2, shared_xaxes=True, vertical_spacing=0.12,
                    subplot_titles=("Tensión (V)", "Corriente (A)",
                                    "Potencias (kW · kVA · kVAr)", "Factor de potencia (cos φ)"))
fig.add_scatter(x=d["t"], y=d["tension_v"], name="Tensión", line=dict(color="#1677C9"), row=1, col=1)
for lim in (f["tension_v"] * (1 - tol), f["tension_v"] * (1 + tol)):
    fig.add_hline(y=lim, line=dict(color=COLORES["rojo"], dash="dot", width=1), row=1, col=1)
fig.add_scatter(x=d["t"], y=d["corriente_a"], name="Corriente", line=dict(color="#0B2545"), row=1, col=2)
fig.add_hline(y=f["corriente_nominal_a"], line=dict(color=COLORES["verde"], dash="dash", width=1),
              row=1, col=2, annotation_text=f"nominal {f['corriente_nominal_a']:.0f} A",
              annotation_position="top left")
fig.add_scatter(x=d["t"], y=d["potencia_kw"], name="Activa (kW)", line=dict(color="#1677C9"), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["potencia_kva"], name="Aparente (kVA)", line=dict(color="#7A7A7A"), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["potencia_kvar"], name="Reactiva (kVAr)", line=dict(color="#E0A800"), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["cos_phi"], name="cos φ", line=dict(color="#6A3FB5"), row=2, col=2)
fig.add_hline(y=config["fp_minimo"], line=dict(color=COLORES["rojo"], dash="dot", width=1), row=2, col=2,
              annotation_text=f"mínimo {config['fp_minimo']}", annotation_position="bottom left")
fig.update_yaxes(range=[0, 1.05], row=2, col=2)
fig.update_xaxes(title_text="Tiempo (s)", row=2, col=1)
fig.update_xaxes(title_text="Tiempo (s)", row=2, col=2)
fig.update_layout(height=600, legend=dict(orientation="h", y=-0.12), margin=dict(t=40))
st.plotly_chart(fig, width="stretch")
st.caption("Simulación del arranque a plena carga (core/arranque.py). Líneas punteadas rojas: límites; "
           "línea verde: corriente nominal.")

# ---------- Historial de lecturas guardadas ----------
with st.expander("Lecturas guardadas de esta máquina"):
    historial = pd.DataFrame(consultar_historial(maquina_id=int(maq["id"]), limite=200))
    if historial.empty:
        st.caption("Todavía no hay lecturas guardadas. Se guardan al activar un escenario en esta máquina.")
    else:
        st.dataframe(
            historial[["fecha_hora", "escenario", "tension_v", "corriente_a", "frecuencia_hz",
                       "factor_potencia", "potencia_activa_kw", "potencia_reactiva_kvar", "origen_dato"]]
            .rename(columns={"fecha_hora": "Fecha y hora", "escenario": "Escenario", "tension_v": "V",
                             "corriente_a": "A", "frecuencia_hz": "Hz", "factor_potencia": "cos φ",
                             "potencia_activa_kw": "kW", "potencia_reactiva_kvar": "kVAr",
                             "origen_dato": "Origen"}),
            hide_index=True, width="stretch")
