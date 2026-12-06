"""Centro de alertas e historial: alertas guardadas por el backend con causa y
recomendación; se cambia su estado (abierta, en revisión, resuelta) con una
observación. También el historial de lecturas y diagnósticos."""
import pandas as pd
import streamlit as st

from components.contexto import obtener_contexto
from components.tarjetas import encabezado
from core.database import actualizar_estado_alerta, consultar_alertas, consultar_historial

ESTADOS = ["abierta", "en_revision", "resuelta"]

obtener_contexto()          # asegura que el escenario activado ya quedó guardado
encabezado("Alertas", "Cada anomalía registrada, su seguimiento y las lecturas guardadas.")

alertas = pd.DataFrame(consultar_alertas(limite=2000))
if alertas.empty:
    st.info("Todavía no hay alertas. Activa un escenario en la barra lateral para generar una.")
    st.stop()
alertas["severidad"] = alertas["severidad"].astype(str).str.capitalize()
alertas["maquina_txt"] = alertas["maquina_codigo"] + " · " + alertas["maquina"]

abiertas = alertas["estado"] != "resuelta"
with st.container(border=True):
    c1, c2, c3, c4 = st.columns(4)
c1.metric("Alertas abiertas", int((alertas["estado"] == "abierta").sum()))
c2.metric("Críticas sin resolver", int((abiertas & (alertas["severidad"] == "Alta")).sum()))
c3.metric("En revisión", int((alertas["estado"] == "en_revision").sum()))
c4.metric("Resueltas", int((alertas["estado"] == "resuelta").sum()))

tab_alertas, tab_historial = st.tabs(["Centro de alertas", "Historial de lecturas"])

# ---------- Centro de alertas ----------
with tab_alertas:
    f1, f2, f3 = st.columns(3)
    sev = f1.multiselect("Severidad", ["Alta", "Media", "Baja"], default=["Alta", "Media"])
    est = f2.multiselect("Estado", ESTADOS, default=["abierta", "en_revision"],
                         format_func=lambda e: e.replace("_", " "))
    maq = f3.multiselect("Máquina", sorted(alertas["maquina_txt"].unique()))
    vista = alertas[alertas["severidad"].isin(sev) & alertas["estado"].isin(est)]
    if maq:
        vista = vista[vista["maquina_txt"].isin(maq)]

    columnas = ["alerta_id", "fecha_hora", "maquina_txt", "tipo_anomalia", "valor_detectado",
                "valor_referencia", "causa_probable", "recomendacion", "severidad", "estado", "observacion"]
    vista = vista[columnas].astype({"valor_detectado": str, "valor_referencia": str})
    editada = st.data_editor(
        vista, key="editor_alertas", hide_index=True, width="stretch",
        disabled=[c for c in columnas if c not in ("estado", "observacion")],
        column_config={
            "alerta_id": st.column_config.NumberColumn("N°", width="small"),
            "fecha_hora": "Fecha y hora", "maquina_txt": "Máquina", "tipo_anomalia": "Anomalía",
            "valor_detectado": "Detectado", "valor_referencia": "Referencia",
            "causa_probable": "Causa probable",
            "recomendacion": st.column_config.TextColumn("Recomendación", width="large"),
            "severidad": "Severidad",
            "estado": st.column_config.SelectboxColumn("Estado", options=ESTADOS, required=True),
            "observacion": st.column_config.TextColumn("Observación"),
        })
    cambios = editada[(editada["estado"] != vista["estado"])
                      | (editada["observacion"].fillna("") != vista["observacion"].fillna(""))]
    b1, b2 = st.columns([1, 3])
    if b1.button(f"Guardar cambios ({len(cambios)})", disabled=cambios.empty, type="primary"):
        for _, fila in cambios.iterrows():
            observacion = fila["observacion"] if isinstance(fila["observacion"], str) and fila["observacion"].strip() else None
            actualizar_estado_alerta(int(fila["alerta_id"]), fila["estado"], observacion)
        st.toast(f"{len(cambios)} alerta(s) actualizada(s)")
        st.rerun()
    b2.caption("Cambia el estado o escribe una observación y presiona Guardar cambios.")

# ---------- Historial de lecturas ----------
with tab_historial:
    historial = pd.DataFrame(consultar_historial(limite=1000))
    if historial.empty:
        st.caption("Todavía no hay lecturas guardadas.")
    else:
        st.dataframe(
            historial[["fecha_hora", "escenario", "codigo", "maquina", "tension_v", "corriente_a",
                       "frecuencia_hz", "factor_potencia", "potencia_activa_kw", "potencia_reactiva_kvar",
                       "energia_kwh", "origen_dato"]]
            .rename(columns={"fecha_hora": "Fecha y hora", "escenario": "Escenario", "codigo": "ID",
                             "maquina": "Máquina", "tension_v": "V", "corriente_a": "A",
                             "frecuencia_hz": "Hz", "factor_potencia": "cos φ", "potencia_activa_kw": "kW",
                             "potencia_reactiva_kvar": "kVAr", "energia_kwh": "kWh",
                             "origen_dato": "Origen"}),
            hide_index=True, width="stretch")
        st.download_button("Descargar historial (CSV)", historial.to_csv(index=False).encode("utf-8"),
                           file_name="picooff_historial.csv", mime="text/csv")
