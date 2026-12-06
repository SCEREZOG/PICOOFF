"""Monitoreo individual: lectura actual del backend con medidores (tensión,
corriente, frecuencia, factor de potencia), curvas del arranque y el
historial de lecturas guardadas de la máquina."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from components.contexto import nombre_escenario, obtener_contexto
from components.marca import AZUL, GRAFITO, GRIS_CLARO
from components.semaforo import COLORES, estado_maquina, hallazgos_de_maquina, semaforo_html
from components.tarjetas import banner_escenario, caja_diagnostico, encabezado, medidor_html
from core.database import consultar_historial


ctx = obtener_contexto()
analisis, config, diagnosticos = ctx["analisis"], ctx["config"], ctx["diagnosticos"]
nombres = {c: a["maquina"]["nombre"] for c, a in analisis.items()}

encabezado("Monitoreo", "Lectura actual de cada máquina, sus límites y su arranque.")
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


INF = float("inf")
g = st.columns(4)
with g[0]:
    medidor_html("Tensión", lec["tension_v"], "V", 0.7 * vn, 1.2 * vn,
                 [(0.85 * vn, "rojo"), (0.9 * vn, "amarillo"), (1.1 * vn, "verde"),
                  (1.15 * vn, "amarillo"), (INF, "rojo")], vn, decimales=0)
with g[1]:
    medidor_html("Corriente", lec["corriente_a"], "A", 0, 1.6 * inom,
                 [(inom, "verde"), (1.2 * inom, "amarillo"), (INF, "rojo")], inom)
with g[2]:
    medidor_html("Frecuencia", lec["frecuencia_hz"], "Hz", fn - 4, fn + 4,
                 [(fn - 2, "rojo"), (fn - 1, "amarillo"), (fn + 1, "verde"),
                  (fn + 2, "amarillo"), (INF, "rojo")], fn, decimales=2)
with g[3]:
    medidor_html("Factor de potencia", lec["factor_potencia"], "", 0.5, 1.0,
                 [(0.7, "rojo"), (0.85, "amarillo"), (INF, "verde")], maq["factor_potencia"], decimales=2)
st.caption("El punto marca el valor actual y la raya, el nominal de la máquina. Las zonas usan los "
           "mismos límites que el diagnóstico.")

with st.container(border=True):
    k = st.columns(5)
k[0].metric("Potencia activa", f"{lec['potencia_activa_kw']:.1f} kW")
k[1].metric("Potencia aparente", f"{lec['potencia_aparente_kva']:.1f} kVA")
k[2].metric("Potencia reactiva", f"{lec['potencia_reactiva_kvar']:.1f} kVAr")
k[3].metric("Energía", f"{lec['energia_kwh']:.1f} kWh", help="En 1 hora de operación")
k[4].metric("Carga", f"{lec['corriente_a'] / inom * 100:.0f} %", help="Corriente / corriente nominal")
if lec.get("corriente_arranque_a"):
    st.caption(f"Corriente de arranque estimada: **{lec['corriente_arranque_a']:.0f} A** "
               f"({lec['corriente_arranque_a'] / inom:.1f} veces la nominal).")
for adv in lec.get("advertencias", []):
    st.caption(adv)

# ---------- Problemas de esta máquina ----------
st.subheader("Problemas detectados")
problemas = hallazgos_de_maquina(codigo, diagnosticos)
if not problemas:
    st.caption("Sin problemas en esta máquina.")
for d in problemas:
    caja_diagnostico(d, con_maquina=False)

# ---------- Curvas del arranque ----------
st.subheader("Arranque: esta máquina segundo a segundo")
modo = st.radio("Arranque", ["Simultáneo", "Escalonado"], horizontal=True, key="modo_monitoreo")
lecturas = ctx["lect_sim"] if modo == "Simultáneo" else ctx["lect_esc"]
d = lecturas[lecturas["maquina"] == codigo]
f = ctx["fichas"][codigo]
tol = config["tolerancia_tension"]
fig = make_subplots(rows=2, cols=2, shared_xaxes=True, vertical_spacing=0.16, horizontal_spacing=0.08,
                    subplot_titles=("Tensión (V)", "Corriente (A)",
                                    "Potencias (kW · kVA · kVAr)", "Factor de potencia (cos φ)"))
fig.add_scatter(x=d["t"], y=d["tension_v"], name="Tensión", line=dict(color=AZUL, width=2), showlegend=False, row=1, col=1)
for lim in (f["tension_v"] * (1 - tol), f["tension_v"] * (1 + tol)):
    fig.add_hline(y=lim, line=dict(color=COLORES["rojo"], dash="dot", width=1), row=1, col=1)
fig.add_scatter(x=d["t"], y=d["corriente_a"], name="Corriente", line=dict(color=GRAFITO, width=2), showlegend=False, row=1, col=2)
fig.add_hline(y=f["corriente_nominal_a"], line=dict(color=COLORES["verde"], dash="dash", width=1),
              row=1, col=2, annotation_text=f"nominal {f['corriente_nominal_a']:.0f} A",
              annotation_position="top right")
fig.add_scatter(x=d["t"], y=d["potencia_kw"], name="Activa (kW)", line=dict(color=AZUL, width=2), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["potencia_kva"], name="Aparente (kVA)", line=dict(color=GRIS_CLARO, width=2), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["potencia_kvar"], name="Reactiva (kVAr)", line=dict(color="#D97706", width=2), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["cos_phi"], name="cos φ", line=dict(color=GRAFITO, width=2), showlegend=False, row=2, col=2)
fig.add_hline(y=config["fp_minimo"], line=dict(color=COLORES["rojo"], dash="dot", width=1), row=2, col=2,
              annotation_text=f"mínimo {config['fp_minimo']}", annotation_position="top right")
fig.update_yaxes(range=[0, 1.05], row=2, col=2)
fig.update_yaxes(range=[min(d["tension_v"].min() * 0.97, f["tension_v"] * 0.8), f["tension_v"] * (1 + tol) * 1.04], row=1, col=1)
fig.update_xaxes(title_text="Tiempo (s)", row=2, col=1)
fig.update_xaxes(title_text="Tiempo (s)", row=2, col=2)
fig.update_layout(height=600, legend=dict(orientation="h", y=-0.12, yanchor="top", x=0, xanchor="left"),
                  margin=dict(t=30))
fig.update_annotations(font=dict(size=13, color="#5B6577"))
st.plotly_chart(fig, width="stretch")
st.caption("Simulación del arranque a plena carga. Líneas punteadas rojas: límites; línea verde: corriente nominal.")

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
