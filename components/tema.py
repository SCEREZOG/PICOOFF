"""Estilos de la app según la línea gráfica, en versión sobria: Inter en toda la
interfaz, bordes finos en lugar de sombras y color solo donde informa (estado).
CSS global y una plantilla de Plotly con los colores de marca."""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from components.marca import AMARILLO, AZUL, CRITICO, GRAFITO, GRIS, GRIS_CLARO, NORMAL

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@700&display=swap');
:root {{
  --grafito:{GRAFITO}; --amarillo:{AMARILLO}; --azul:{AZUL}; --gris:{GRIS}; --gris2:{GRIS_CLARO};
  --borde:#E6E8EC; --suave:#F6F7F9;
}}
.block-container {{ padding-top:4.6rem; padding-bottom:4rem; max-width:1240px; }}
h1 {{ letter-spacing:-0.02em; }}
h2, h3 {{ letter-spacing:-0.01em; }}
[data-testid="stMain"] {{ font-variant-numeric:tabular-nums; }}

/* Métricas: sin tarjeta propia; se agrupan dentro de un contenedor con borde */
[data-testid="stMetric"] {{ padding:2px 0; }}
[data-testid="stMetricLabel"] p {{ font-size:.8rem; color:var(--gris); font-weight:500; }}
[data-testid="stMetricValue"] {{ font-size:1.55rem; letter-spacing:-0.01em; }}
[data-testid="stMetricDelta"] {{ background:none !important; padding:0 !important; font-size:.8rem; }}

/* Barra lateral */
section[data-testid="stSidebar"] .pc-eslogan {{ color:#9AA4B2; font-size:.82rem; margin:.5rem 0 .2rem; }}

/* Encabezado de página */
.pc-head {{ display:flex; justify-content:space-between; align-items:flex-end; gap:16px;
  margin-bottom:1rem; }}
.pc-head h1 {{ padding:0; margin:0; font-size:1.75rem; line-height:1.2; }}
.pc-sub {{ color:var(--gris); font-size:.92rem; margin-top:.25rem; }}
.pc-head-der {{ text-align:right; font-size:.82rem; color:var(--gris); white-space:nowrap; }}
.pc-head-der .pc-estado {{ font-size:.92rem; margin-left:6px; }}

/* Estado: punto de color + palabra */
.pc-estado {{ display:inline-flex; align-items:center; gap:6px; font-size:.8rem; font-weight:500;
  color:var(--grafito); white-space:nowrap; line-height:1.4; }}
.pc-estado i {{ width:8px; height:8px; border-radius:50%; display:inline-block; flex-shrink:0; }}

/* Franja del escenario activo */
.pc-escenario {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap; padding:10px 14px;
  border:1px solid var(--borde); background:var(--suave); border-radius:8px; margin:0 0 1.25rem;
  font-size:.88rem; }}
.pc-escenario.pc-anomalia {{ background:#FEF2F2; border-color:#FBD5D5; }}
.pc-escenario b {{ font-weight:600; }}
.pc-escenario .pc-reg {{ color:var(--gris); margin-left:auto; font-size:.82rem; }}

/* Diagnóstico */
.pc-diag {{ border:1px solid var(--borde); border-radius:8px; padding:14px 16px; margin-bottom:10px;
  background:#fff; }}
.pc-diag .pc-cab {{ display:flex; align-items:baseline; gap:10px; flex-wrap:wrap; }}
.pc-diag .pc-tit {{ font-weight:600; font-size:.98rem; }}
.pc-diag .pc-maq {{ color:var(--gris); font-size:.85rem; margin-left:auto; }}
.pc-diag .pc-val {{ font-size:.85rem; color:var(--gris); margin:.2rem 0 .7rem; }}
.pc-diag .pc-val b {{ color:var(--grafito); font-weight:600; }}
.pc-diag .pc-cols {{ display:grid; grid-template-columns:1fr 1fr; gap:6px 24px; font-size:.88rem; }}
.pc-diag .pc-cols span {{ display:block; color:var(--gris); font-size:.76rem; margin-bottom:2px; }}
@media (max-width:700px) {{ .pc-diag .pc-cols {{ grid-template-columns:1fr; }} }}

/* Tarjeta de máquina */
.pc-maqcab {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
.pc-maqtit {{ font-weight:600; font-size:.95rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.pc-maqsub {{ color:var(--gris); font-size:.8rem; margin-top:1px; }}
.pc-cifra {{ font-weight:600; font-size:1.55rem; letter-spacing:-0.01em; margin:.6rem 0 .1rem; }}
.pc-cifra small {{ font-size:.85rem; color:var(--gris); font-weight:500; margin-left:3px; }}
.pc-datos {{ display:flex; gap:14px; color:var(--gris); font-size:.8rem; }}
.pc-datos b {{ color:var(--grafito); font-weight:600; }}
.pc-barra {{ height:4px; background:#EDEFF2; border-radius:99px; overflow:hidden; margin:.6rem 0 .45rem; }}
.pc-barra > div {{ height:100%; border-radius:99px; }}
.pc-problemas {{ color:var(--gris); font-size:.8rem; min-height:1.2rem; white-space:nowrap; overflow:hidden;
  text-overflow:ellipsis; }}

/* Tarjeta de medición */
.pc-med {{ border:1px solid var(--borde); border-radius:8px; padding:14px 16px 12px; background:#fff;
  margin-bottom:.35rem; }}
.pc-med .pc-medcab {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
.pc-med .pc-medtit {{ font-size:.8rem; color:var(--gris); font-weight:500; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; }}
.pc-med .pc-medval {{ font-weight:600; font-size:1.6rem; letter-spacing:-0.01em; line-height:1.15;
  margin:.5rem 0 .1rem; white-space:nowrap; }}
.pc-med .pc-medval small {{ font-size:.85rem; color:var(--gris); font-weight:500; margin-left:4px; }}
.pc-med .pc-meddif {{ font-size:.78rem; color:var(--gris); margin-bottom:.8rem; white-space:nowrap; }}
.pc-med .pc-zonas {{ position:relative; display:flex; height:6px; border-radius:99px; }}
.pc-med .pc-zonas > span {{ height:100%; }}
.pc-med .pc-zonas > span:first-child {{ border-radius:99px 0 0 99px; }}
.pc-med .pc-zonas > span:last-of-type {{ border-radius:0 99px 99px 0; }}
.pc-med .pc-nom {{ position:absolute; top:-3px; width:2px; height:12px; background:var(--grafito);
  opacity:.55; transform:translateX(-1px); }}
.pc-med .pc-pos {{ position:absolute; top:50%; width:12px; height:12px; border-radius:50%; background:#fff;
  border:2.5px solid var(--c); transform:translate(-50%,-50%); }}
.pc-med .pc-escala {{ display:flex; justify-content:space-between; font-size:.72rem; color:var(--gris2);
  margin-top:.5rem; }}
</style>
"""


def aplicar_tema():
    """Inyecta el CSS de marca. Se llama en cada ejecución desde app.py."""
    st.html(CSS)


# ---------- Plotly ----------
pio.templates["picoff"] = go.layout.Template(
    layout=go.Layout(
        font=dict(family="Inter, sans-serif", color=GRAFITO, size=13),
        title=dict(font=dict(family="Inter, sans-serif", size=15, color=GRAFITO, weight=600),
                   x=0, xanchor="left", y=0.98, yanchor="top"),
        colorway=[AZUL, GRAFITO, "#D97706", NORMAL, CRITICO, GRIS_CLARO],
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor="#F0F2F5", linecolor="#E6E8EC", zerolinecolor="#E6E8EC", ticks="",
                   title=dict(font=dict(size=12, color=GRIS))),
        yaxis=dict(gridcolor="#F0F2F5", linecolor="#E6E8EC", zerolinecolor="#E6E8EC", ticks="",
                   title=dict(font=dict(size=12, color=GRIS))),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, font=dict(size=12),
                    bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(font=dict(family="Inter, sans-serif")),
        margin=dict(t=48, l=8, r=8, b=8),
    )
)
pio.templates.default = "plotly_white+picoff"
