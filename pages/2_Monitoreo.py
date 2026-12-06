"""Monitoreo individual: valores actuales y gráficas de tensión, corriente,
potencias y factor de potencia de una máquina, con sus límites."""
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from components.contexto import obtener_contexto
from components.semaforo import estado_maquina, hallazgos_de_maquina, semaforo_html
from components.tarjetas import banner_escenario, encabezado
from components.arduino_panel import mostrar_panel_arduino

ctx = obtener_contexto()
maquinas, config, hallazgos = ctx["maquinas"], ctx["config"], ctx["hallazgos"]
nombres = dict(zip(maquinas["id"], maquinas["nombre"]))

encabezado("Monitoreo por máquina")
banner_escenario(ctx["fallas"])

c1, c2 = st.columns([2, 1])
mid = c1.selectbox("Máquina", list(maquinas["id"]), key="maquina_monitoreo",
                   format_func=lambda i: f"{i} · {nombres[i]}")
modo = c2.radio("Arranque", ["Simultáneo", "Escalonado"], horizontal=True, key="modo_monitoreo")

lecturas = ctx["lect_sim"] if modo == "Simultáneo" else ctx["lect_esc"]
d = lecturas[lecturas["maquina"] == mid]
f = ctx["fichas"][mid]
m = maquinas.set_index("id").loc[mid]
actual = d.iloc[-1]
i_nom = f["corriente_nominal_a"]

# ---------- Estado y valores actuales ----------
estado = estado_maquina(mid, hallazgos)
st.markdown(f"### {mid} · {m['nombre']} &nbsp; " + semaforo_html(estado, tamano=16),
            unsafe_allow_html=True)
st.caption(f"{m['funcion']} · {m['area']} · {m['potencia_kw']:g} kW · {f['tension_v']:.0f} V · "
           f"{f['fases']} fases · arranque {f['tipo_arranque']}")

k = st.columns(4)
k[0].metric("Tensión", f"{actual['tension_v']:.0f} V",
            f"{(actual['tension_v'] / f['tension_v'] - 1) * 100:+.1f} % vs nominal", delta_color="off")
k[1].metric("Corriente", f"{actual['corriente_a']:.1f} A",
            f"{actual['corriente_a'] / i_nom * 100:.0f} % de carga", delta_color="off")
k[2].metric("Factor de potencia", f"{actual['cos_phi']:.2f}")
k[3].metric("Frecuencia", f"{actual['frecuencia_hz']:.2f} Hz")
k = st.columns(4)
k[0].metric("Potencia activa", f"{actual['potencia_kw']:.1f} kW")
k[1].metric("Potencia aparente", f"{actual['potencia_kva']:.1f} kVA")
k[2].metric("Potencia reactiva", f"{actual['potencia_kvar']:.1f} kVAr")

# ---------- Gráficas ----------
tol = config["tolerancia_tension"]
fig = make_subplots(rows=2, cols=2, shared_xaxes=True, vertical_spacing=0.12,
                    subplot_titles=("Tensión (V)", "Corriente (A)",
                                    "Potencias (kW · kVA · kVAr)", "Factor de potencia (cos φ)"))
fig.add_scatter(x=d["t"], y=d["tension_v"], name="Tensión", line=dict(color="#1677C9"), row=1, col=1)
for lim in (f["tension_v"] * (1 - tol), f["tension_v"] * (1 + tol)):
    fig.add_hline(y=lim, line=dict(color="#C62828", dash="dot", width=1), row=1, col=1)

fig.add_scatter(x=d["t"], y=d["corriente_a"], name="Corriente", line=dict(color="#0B2545"), row=1, col=2)
fig.add_hline(y=i_nom, line=dict(color="#2E9D57", dash="dash", width=1), row=1, col=2,
              annotation_text=f"nominal {i_nom:.0f} A", annotation_position="top left")

fig.add_scatter(x=d["t"], y=d["potencia_kw"], name="Activa (kW)", line=dict(color="#1677C9"), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["potencia_kva"], name="Aparente (kVA)", line=dict(color="#7A7A7A"), row=2, col=1)
fig.add_scatter(x=d["t"], y=d["potencia_kvar"], name="Reactiva (kVAr)", line=dict(color="#E0A800"), row=2, col=1)

fig.add_scatter(x=d["t"], y=d["cos_phi"], name="cos φ", line=dict(color="#6A3FB5"), row=2, col=2)
fig.add_hline(y=config["fp_minimo"], line=dict(color="#C62828", dash="dot", width=1), row=2, col=2,
              annotation_text=f"mínimo {config['fp_minimo']}", annotation_position="bottom left")
fig.update_yaxes(range=[0, 1.05], row=2, col=2)

fig.update_xaxes(title_text="Tiempo (s)", row=2, col=1)
fig.update_xaxes(title_text="Tiempo (s)", row=2, col=2)
fig.update_layout(height=620, legend=dict(orientation="h", y=-0.12), margin=dict(t=40))
st.plotly_chart(fig, width="stretch")
st.caption("Líneas punteadas rojas: límites (tensión ±"
           f"{tol * 100:.0f} %, cos φ mínimo). Línea verde: corriente nominal de la máquina.")

# ---------- Problemas de esta máquina ----------
st.subheader("Problemas detectados")
problemas = hallazgos_de_maquina(mid, hallazgos)
if not problemas:
    st.success("Sin problemas en esta máquina.")
for h in problemas:
    caja = st.error if h["severidad"] == "Alta" else st.warning
    caja(f"**{h['problema']}** · {h['detalle']}\n\n*Causa probable:* {h['causa']}\n\n"
         f"*Recomendación:* {h['propuesta']}")

# ---------- Selector f?sico Arduino ----------
mostrar_panel_arduino(mid)
