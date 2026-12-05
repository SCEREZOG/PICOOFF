"""Análisis económico: energía mensual por máquina, costo y capacitores.
Los precios y la tarifa los completa Helen en data/config.json con su fuente."""
import streamlit as st

from components.contexto import obtener_contexto
from components.tarjetas import banner_escenario, encabezado

ctx = obtener_contexto()
maquinas, config, ultimo, hallazgos = ctx["maquinas"], ctx["config"], ctx["ultimo"], ctx["hallazgos"]

encabezado("Análisis económico")
banner_escenario(ctx["fallas"])

tarifa = config["tarifa_energia_bs_kwh"]
precio_kvar = config["costo_capacitor_bs_kvar"]
dias = config["dias_operacion_mes"]

# energía de cada máquina con sus propias horas de operación (ficha técnica)
consumo = ultimo[["maquina", "nombre", "potencia_kw"]].merge(
    maquinas[["id", "horas_dia"]], left_on="maquina", right_on="id")
sin_horas = consumo[consumo["horas_dia"].isna()]
if not sin_horas.empty:
    st.warning("Faltan las horas de operación de: " + ", ".join(sin_horas["maquina"])
               + ". No se cuentan en la energía mensual.")
consumo["kwh_mes"] = consumo["potencia_kw"] * consumo["horas_dia"].fillna(0) * dias
kwh_mes = consumo["kwh_mes"].sum()

c1, c2 = st.columns(2)
c1.metric("Energía mensual estimada", f"{kwh_mes:,.0f} kWh",
          help=f"Σ kW × h/día de cada máquina × {dias} días")
if tarifa is None:
    st.info("Falta la tarifa real (Bs/kWh) en data/config.json. Helen la completa con su fuente.")
else:
    c2.metric("Costo mensual estimado de energía", f"Bs {kwh_mes * tarifa:,.0f}",
              help=f"{kwh_mes:,.0f} kWh × Bs {tarifa}/kWh")
st.dataframe(
    consumo[["maquina", "nombre", "potencia_kw", "horas_dia", "kwh_mes"]].round(1)
    .rename(columns={"maquina": "ID", "nombre": "Máquina", "potencia_kw": "kW",
                     "horas_dia": "h/día", "kwh_mes": "kWh/mes"}),
    hide_index=True, width="stretch")

kvar_total = sum(h.get("kvar", 0) for h in hallazgos)
if kvar_total:
    st.subheader("Corrección del factor de potencia")
    st.write(f"Capacitores propuestos: **{kvar_total:.1f} kVAr** en total.")
    if precio_kvar is None:
        st.info("Falta el precio por kVAr del banco de capacitores para calcular la inversión.")
    else:
        st.metric("Inversión en capacitores", f"Bs {kvar_total * precio_kvar:,.0f}")
st.caption("Estimaciones con datos simulados: no son ahorros medidos.")
