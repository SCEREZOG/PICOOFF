"""Estimación económica con tarifas documentadas por empresa."""
from datetime import date

import pandas as pd
import streamlit as st

from components.contexto import obtener_contexto
from components.tarjetas import banner_escenario, encabezado
from core.database import consultar_historial_economico, consultar_tarifas, registrar_tarifa
from core.servicio import calcular_estimacion_economica


ctx = obtener_contexto()
maquinas, config, ultimo = ctx["maquinas"], ctx["config"], ctx["ultimo"]
encabezado("Análisis económico")
banner_escenario(ctx["fallas"])

dias = int(config.get("dias_operacion_mes", 25))
tarifa_configurada = config.get("tarifa_energia_bs_kwh")
precio_kvar_configurado = config.get("costo_capacitor_bs_kvar")
consumo = ultimo[["maquina", "nombre", "potencia_kw"]].merge(
    maquinas[["id", "horas_dia"]], left_on="maquina", right_on="id")
sin_horas = consumo[consumo["horas_dia"].isna()]
if not sin_horas.empty:
    st.warning("Faltan las horas de operación de: " + ", ".join(sin_horas["maquina"])
               + ". No se incluyen en la estimación.")
consumo["kwh_mes"] = consumo["potencia_kw"] * consumo["horas_dia"].fillna(0) * dias
kwh_mes = float(consumo["kwh_mes"].sum())
demanda_kw = float(ctx["tot_sim"]["potencia_total_kw"].max())

c1, c2 = st.columns(2)
c1.metric("Energía mensual proyectada · DATOS DE PRUEBA", f"{kwh_mes:,.0f} kWh",
          help="Proyección con potencias simuladas, horas de ficha y días de configuración.")
c2.metric("Demanda máxima simulada", f"{demanda_kw:,.1f} kW")
st.dataframe(
    consumo[["maquina", "nombre", "potencia_kw", "horas_dia", "kwh_mes"]].round(1)
    .rename(columns={"maquina": "ID", "nombre": "Máquina", "potencia_kw": "kW simulados",
                     "horas_dia": "h/día", "kwh_mes": "kWh/mes proyectados"}),
    hide_index=True, width="stretch")
st.caption("DATOS DE PRUEBA: las lecturas y la proyección son simuladas; no equivalen a consumo medido.")
st.info("ESTIMACIONES DE PRUEBA: los importes calculados no representan costos facturados ni ahorros comprobados.")

# Conserva los campos de costo del esquema anterior; su tarifa no se considera
# verificada por estar presente en configuración.
st.subheader("Costos operativos configurados")
if tarifa_configurada is None:
    st.info("Tarifa de energía: PENDIENTE DE VERIFICACIÓN. No se calcula un costo mensual con una tarifa ausente.")
else:
    st.metric("Costo mensual estimado de energía · ESTIMACIÓN DE PRUEBA",
              f"Bs {kwh_mes * float(tarifa_configurada):,.2f}")
    st.warning("Tarifa eléctrica configurada: PENDIENTE DE VERIFICACIÓN. Este cálculo usa datos de prueba y no equivale a una factura.")

st.subheader("Tarifas de la empresa")
with st.expander("Registrar tarifa desde fuente oficial o factura"):
    with st.form("registrar_tarifa"):
        empresa = st.text_input("Empresa")
        distribuidora = st.text_input("Distribuidora")
        categoria = st.text_input("Categoría tarifaria")
        nivel = st.text_input("Nivel de tensión")
        desde = st.date_input("Vigente desde", value=date.today())
        tiene_fin = st.checkbox("La tarifa tiene fecha final de vigencia")
        hasta = st.date_input("Vigente hasta", value=date.today()) if tiene_fin else None
        fuente = st.text_input("Fuente oficial o referencia de factura")
        resolucion = st.text_input("Resolución (si corresponde)")
        verificada = st.checkbox("He contrastado los datos con la fuente indicada")
        fecha_verificacion = st.date_input("Fecha de verificación de la fuente", value=date.today()) if verificada else None
        requeridos = st.multiselect(
            "Conceptos que deben aparecer para este cálculo",
            ["energia", "demanda", "cargo_fijo", "otros", "impuesto"],
            default=["energia"])
        conceptos = []
        definiciones = [
            ("energia", "Tarifa de energía", "energia", "energia_kwh", "Bs/kWh"),
            ("demanda", "Cargo por demanda o potencia", "demanda", "demanda_kw", "Bs/kW"),
            ("cargo_fijo", "Cargo fijo", "fijo", "periodo", "Bs/período"),
            ("otros", "Otros cargos por período", "otro", "periodo", "Bs/período"),
            ("impuesto", "Impuesto/tasa como porcentaje del subtotal", "impuesto", "subtotal", "%"),
        ]
        for codigo, nombre, tipo, base, unidad in definiciones:
            if st.checkbox(f"Registrar: {nombre}", key=f"incluir_{codigo}"):
                valor = st.number_input(f"Valor · {nombre} ({unidad})", min_value=0.0, value=0.0,
                                        step=0.01, key=f"valor_{codigo}")
                conceptos.append({"codigo": codigo, "nombre": nombre, "tipo": tipo,
                                  "base_calculo": base, "valor": valor, "unidad": unidad})
        guardar = st.form_submit_button("Guardar tarifa")
    if guardar:
        try:
            tarifa_id = registrar_tarifa({
                "empresa": empresa, "distribuidora": distribuidora,
                "categoria": categoria, "nivel_tension": nivel,
                "vigencia_desde": desde.isoformat(),
                "vigencia_hasta": hasta.isoformat() if hasta else None,
                "fuente": fuente, "resolucion": resolucion or None,
                "verificada": verificada, "conceptos_requeridos": requeridos,
                "fecha_verificacion": fecha_verificacion.isoformat() if fecha_verificacion else None,
            }, conceptos)
            st.success(f"Tarifa registrada con ID {tarifa_id}.")
            st.rerun()
        except (ValueError, TypeError) as error:
            st.error(str(error))

tarifas = consultar_tarifas(incluir_vencidas=True)
if tarifas:
    tabla_tarifas = pd.DataFrame([{
        "ID": t["id"], "Empresa": t["empresa"], "Distribuidora": t["distribuidora"],
        "Categoría": t["categoria"], "Tensión": t["nivel_tension"],
        "Desde": t["vigencia_desde"], "Hasta": t["vigencia_hasta"] or "Sin fecha final",
        "Fuente": t["fuente"] or "Pendiente de fuente",
        "Estado de verificación": "Verificada por usuario" if t["verificada"] else "PENDIENTE DE VERIFICACIÓN",
        "Fecha verificación": t["fecha_verificacion"] or "Pendiente",
    } for t in tarifas])
    st.dataframe(tabla_tarifas, hide_index=True, width="stretch")
else:
    st.info("Aún no hay tarifas registradas. No se usa una tarifa CRE predeterminada.")

opciones = {"Sin tarifa registrada": None}
opciones.update({f"#{t['id']} · {t['empresa']} · {t['categoria']} · {t['vigencia_desde']}": t["id"] for t in tarifas})
with st.form("calcular_estimacion_economica"):
    etiqueta = st.selectbox("Tarifa para el cálculo", list(opciones))
    periodo = st.date_input("Fecha del período estimado", value=date.today(), key="periodo_economico")
    calcular = st.form_submit_button("Calcular estimación")
if calcular:
    try:
        respuesta = calcular_estimacion_economica({
            "tarifa_id": opciones[etiqueta], "energia_kwh": kwh_mes,
            "demanda_kw": demanda_kw, "origen_lecturas": "simulado",
            "periodo": periodo.isoformat(),
            "escenario_id": ctx.get("escenario_ids", {}).get("simultaneo"),
            "maquina_ids": [str(x) for x in consumo["maquina"].tolist()],
        })
        factura = respuesta["factura"]
        tarifa_usada = factura.get("tarifa_utilizada") or {}
        if tarifa_usada and not tarifa_usada.get("verificada"):
            st.error("DATOS DE PRUEBA y ESTIMACIONES DE PRUEBA. Tarifa eléctrica: PENDIENTE DE VERIFICACIÓN. El importe no es un costo facturado.")
        elif factura["estado"] == "estimacion_parcial":
            st.warning("Estimación parcial de prueba: faltan conceptos o verificaciones; no es una factura completa.")
        else:
            st.info("ESTIMACIÓN DE PRUEBA con los conceptos registrados; validar tarifa, vigencia y fuente antes de interpretar el importe.")
        if factura["desglose"]:
            st.metric("Importe · ESTIMACIÓN DE PRUEBA", f"Bs {factura['total_estimado_bs']:,.2f}")
            st.dataframe(pd.DataFrame(factura["desglose"]), hide_index=True, width="stretch")
        else:
            st.info("Sin tarifas o conceptos registrados no se calcula ningún importe.")
        st.write({"Fuente": factura["fuente"], "Vigencia": factura["vigencia"],
                  "Origen de lecturas": factura["origen_lecturas"],
                  "Escenario de referencia": respuesta["referencias"]["escenario_id"],
                  "Conceptos faltantes": factura["conceptos_faltantes"],
                  "Historial económico ID": respuesta["historial_id"]})
    except (ValueError, TypeError) as error:
        st.error(str(error))

st.subheader("Historial persistente de estimaciones")
historial = consultar_historial_economico(limite=20)
if historial:
    st.dataframe(pd.DataFrame([{
        "ID": item["id"], "Fecha de cálculo": item["fecha_calculo"],
        "Período estimado": item["parametros"].get("periodo", "No indicado"),
        "Origen del consumo": item["resultado"].get("origen_lecturas", "No especificado"),
        "Estado": item["resultado"].get("estado", "No especificado"),
        "Importe · ESTIMACIÓN DE PRUEBA (Bs)": item["resultado"].get("total_estimado_bs", 0),
    } for item in historial]), hide_index=True, width="stretch")
else:
    st.caption("Aún no hay estimaciones guardadas en el historial.")

kvar_total = sum(h.get("kvar") or 0 for h in ctx["hallazgos"])
if kvar_total:
    st.subheader("Corrección del factor de potencia")
    st.write(f"Compensación reactiva · DATOS DE PRUEBA: **{kvar_total:.1f} kVAr**.")
    if precio_kvar_configurado is None:
        st.info("Costo del banco de capacitores: pendiente de ingreso; no se calcula inversión.")
    else:
        st.metric("Inversión estimada · ESTIMACIÓN DE PRUEBA",
                  f"Bs {kvar_total * float(precio_kvar_configurado):,.2f}")
    st.caption("El dimensionamiento debe validarse con mediciones y evaluación técnica.")
