"""Análisis económico: energía mensual por máquina, factura estimada antes y
después del arranque escalonado (core/economia.py) y capacitores.
La tarifa y los precios los completa Helen en data/config.json con su fuente."""
import streamlit as st

from components.contexto import energia_mensual, obtener_contexto, picos_de_demanda
from components.tarjetas import banner_escenario, encabezado
from core.arranque import kvar_capacitor
from core.servicio import calcular_estimacion_economica, comparar_escenarios_economicos

ctx = obtener_contexto()
config = ctx["config"]

encabezado("Análisis económico", "Energía, demanda y factura estimada antes y después de escalonar.")
banner_escenario(ctx["escenario"], ctx["ultimo_registro"])

# ---------- Energía ----------
tabla, sin_horas = energia_mensual(ctx)
if sin_horas:
    st.warning("Faltan las horas de operación de: " + ", ".join(sin_horas)
               + ". No se cuentan en la energía mensual.")
kwh_mes = float(tabla["kwh_mes"].sum())
kw_sim, kw_esc = picos_de_demanda(ctx)

with st.container(border=True):
    c1, c2, c3 = st.columns(3)
c1.metric("Energía mensual estimada", f"{kwh_mes:,.0f} kWh",
          help=f"Σ kW × h/día de cada máquina × {config['dias_operacion_mes']} días")
c2.metric("Demanda máxima, simultáneo", f"{kw_sim:,.0f} kW")
c3.metric("Demanda máxima, escalonado", f"{kw_esc:,.0f} kW",
          f"-{kw_sim - kw_esc:,.0f} kW", delta_color="inverse")
st.dataframe(
    tabla[["codigo", "nombre", "kw", "horas_dia", "kwh_mes"]].round(1)
    .rename(columns={"codigo": "ID", "nombre": "Máquina", "kw": "kW", "horas_dia": "h/día",
                     "kwh_mes": "kWh/mes"}),
    hide_index=True, width="stretch")

# ---------- Factura antes y después ----------
st.subheader("Factura estimada: antes y después de escalonar")
tarifa_e = config.get("tarifa_energia_bs_kwh")
tarifa_d = config.get("cargo_demanda_bs_kw")
if tarifa_e is None or tarifa_d is None:
    st.info("Falta la tarifa real en data/config.json: `tarifa_energia_bs_kwh` y `cargo_demanda_bs_kw` "
            "(Helen, con su fuente CRE). Con esos dos valores aquí aparece la factura y el ahorro.")
else:
    base = {"energia_kwh": kwh_mes, "tarifa_energia_bs_kwh": tarifa_e, "tarifa_demanda_bs_kw": tarifa_d}
    antes = calcular_estimacion_economica({**base, "demanda_kw": kw_sim})["factura"]
    despues = calcular_estimacion_economica({**base, "demanda_kw": kw_esc})["factura"]
    comp = comparar_escenarios_economicos(antes, despues)["comparacion"]
    with st.container(border=True):
        f1, f2, f3 = st.columns(3)
    f1.metric("Factura actual (simultáneo)", f"Bs {comp['costo_antes_bs']:,.0f}")
    f2.metric("Factura con arranque escalonado", f"Bs {comp['costo_despues_bs']:,.0f}")
    f3.metric("Ahorro estimado al mes", f"Bs {comp['ahorro_estimado_bs']:,.0f}",
              f"{comp['variacion_porcentual']:.1f} %" if comp["variacion_porcentual"] is not None else None)
    st.caption(f"{antes['advertencia']} {comp['advertencia']}")

# ---------- Capacitores ----------
objetivo = config["fp_objetivo"]
kvar = {c: kvar_capacitor(a["lectura"]["potencia_activa_kw"], a["lectura"]["factor_potencia"], objetivo)
        for c, a in ctx["analisis"].items()}
kvar_total = sum(kvar.values())
if kvar_total:
    st.subheader("Corrección del factor de potencia")
    detalle = ", ".join(f"{c}: {q:.1f}" for c, q in kvar.items() if q > 0)
    st.write(f"Capacitores para llegar a cos φ {objetivo}: **{kvar_total:.1f} kVAr** en total ({detalle}).")
    precio = config.get("costo_capacitor_bs_kvar")
    if precio is None:
        st.info("Falta el precio por kVAr del banco de capacitores para calcular la inversión.")
    else:
        st.metric("Inversión en capacitores", f"Bs {kvar_total * precio:,.0f}")
st.caption("Estimaciones con datos simulados: no son ahorros medidos.")
