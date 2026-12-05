"""Centro de alertas e historial: todas las alertas guardadas en picooff.db,
con su causa y recomendación; se pueden marcar como resueltas."""
import plotly.graph_objects as go
import streamlit as st

from components.contexto import obtener_contexto
from components.tarjetas import encabezado
from core.database import actualizar_estado_alerta, leer_historial

obtener_contexto()          # asegura que el escenario actual ya quedó guardado
encabezado("Alertas e historial")

hist = leer_historial()
escenarios, alertas = hist["escenarios"], hist["alertas"]
if escenarios.empty:
    st.info("Todavía no hay escenarios guardados.")
    st.stop()

abiertas = alertas["estado"] == "abierta"
c1, c2, c3, c4 = st.columns(4)
c1.metric("Alertas abiertas", int(abiertas.sum()))
c2.metric("Críticas abiertas", int((abiertas & (alertas["severidad"] == "Alta")).sum()))
c3.metric("Resueltas", int((~abiertas).sum()))
c4.metric("Escenarios guardados", len(escenarios))

tab_alertas, tab_historial = st.tabs(["Centro de alertas", "Historial de escenarios"])

# ---------- Centro de alertas ----------
with tab_alertas:
    f1, f2, f3 = st.columns(3)
    sev = f1.multiselect("Severidad", ["Alta", "Media", "Baja"], default=["Alta", "Media"])
    est = f2.multiselect("Estado", ["abierta", "resuelta"], default=["abierta"])
    maq = f3.multiselect("Máquina", sorted(alertas["maquina"].unique()))
    vista = alertas[alertas["severidad"].isin(sev) & alertas["estado"].isin(est)]
    if maq:
        vista = vista[vista["maquina"].isin(maq)]

    columnas = ["id", "fecha_hora", "escenario_nombre", "maquina", "problema", "causa",
                "recomendacion", "severidad", "estado"]
    editada = st.data_editor(
        vista[columnas], key="editor_alertas", hide_index=True, width="stretch",
        disabled=[c for c in columnas if c != "estado"],
        column_config={
            "id": st.column_config.NumberColumn("N°", width="small"),
            "fecha_hora": "Fecha y hora", "escenario_nombre": "Escenario",
            "maquina": "Máquina", "problema": "Problema", "causa": "Causa probable",
            "recomendacion": st.column_config.TextColumn("Recomendación", width="large"),
            "severidad": "Severidad",
            "estado": st.column_config.SelectboxColumn("Estado", options=["abierta", "resuelta"],
                                                       required=True),
        })
    cambios = editada[editada["estado"] != vista["estado"]]
    b1, b2 = st.columns([1, 3])
    if b1.button(f"Guardar cambios ({len(cambios)})", disabled=cambios.empty, type="primary"):
        for estado, grupo in cambios.groupby("estado"):
            actualizar_estado_alerta(grupo["id"], estado)
        st.toast(f"{len(cambios)} alerta(s) actualizada(s)")
        st.rerun()
    b2.caption("Cambia el estado en la columna Estado y presiona Guardar cambios.")

# ---------- Historial de escenarios ----------
with tab_historial:
    st.dataframe(
        escenarios[["id", "fecha_hora", "nombre", "arranque", "alertas", "origen"]]
        .rename(columns={"id": "N°", "fecha_hora": "Fecha y hora", "nombre": "Escenario",
                         "arranque": "Arranque", "alertas": "Alertas", "origen": "Origen"}),
        hide_index=True, width="stretch")

    elegido = st.selectbox(
        "Ver lecturas de un escenario", escenarios["id"],
        format_func=lambda i: f"#{i} · " + escenarios.loc[escenarios["id"] == i, "nombre"].iloc[0])
    lect_hist = leer_historial(elegido)["lecturas"]
    if not lect_hist.empty:
        por_seg = lect_hist.groupby("fecha_hora").agg(
            corriente_a=("corriente_a", "sum"), potencia_kw=("potencia_kw", "sum"),
            potencia_kvar=("potencia_kvar", "sum")).reset_index()
        c1, c2, c3 = st.columns(3)
        c1.metric("Pico de corriente", f"{por_seg['corriente_a'].max():,.0f} A")
        c2.metric("Pico de potencia", f"{por_seg['potencia_kw'].max():,.0f} kW")
        c3.metric("Pico de reactiva", f"{por_seg['potencia_kvar'].max():,.0f} kVAr")
        fig = go.Figure()
        fig.add_scatter(x=por_seg["fecha_hora"], y=por_seg["corriente_a"],
                        name="Corriente total", line=dict(color="#1677C9"))
        fig.update_layout(title="Corriente total registrada", xaxis_title="Hora",
                          yaxis_title="Corriente (A)", height=380)
        st.plotly_chart(fig, width="stretch")
        st.download_button("Descargar lecturas (CSV)", lect_hist.to_csv(index=False).encode("utf-8"),
                           file_name=f"picooff_escenario_{elegido}.csv", mime="text/csv")
