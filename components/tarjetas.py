"""Piezas visuales reutilizables: encabezado de página, escenario activo,
tarjeta de máquina y caja de diagnóstico."""
import streamlit as st

from components.semaforo import estado_maquina, hallazgos_de_maquina, semaforo_html


def encabezado(titulo, subtitulo=None):
    st.title(titulo)
    st.caption(subtitulo or "PICOFF · Monitoreo, diagnóstico y ahorro eléctrico · datos simulados")


def banner_escenario(escenario, registro=None):
    """Muestra qué escenario está activo. Hoy viene de la barra lateral;
    con el Arduino vendrá del DIP switch y se verá igual."""
    if escenario["maquina"] is None:
        st.success("**Escenario activo:** operación normal")
        return
    texto = f"**Escenario activo:** {escenario['nombre'].lower()} en {escenario['maquina']}"
    if registro:
        texto += (f" · registrado como escenario #{registro['escenario']['id']} "
                  f"con {registro['cantidad_anomalias']} alerta(s)")
    st.warning(texto)


def _num(valor, decimales=2):
    """Valores del diagnóstico: números con formato, textos tal cual."""
    if isinstance(valor, (int, float)):
        return f"{valor:,.{decimales}f}"
    return "—" if valor is None else str(valor)


def caja_diagnostico(d, con_maquina=True):
    """Un diagnóstico del backend con causa y recomendación."""
    caja = st.error if str(d["severidad"]).capitalize() == "Alta" else st.warning
    titulo = f"**{d['tipo_anomalia']}**"
    if con_maquina:
        titulo += f" · {d['maquina_codigo']} {d['maquina']}"
    caja(f"{titulo} · severidad {str(d['severidad']).lower()}\n\n"
         f"{d['variable_afectada']}: {_num(d['valor_detectado'])} "
         f"(referencia: {_num(d['valor_referencia'])})\n\n"
         f"*Causa probable:* {d['causa_probable']}\n\n*Recomendación:* {d['recomendacion']}")


def tarjeta_maquina(maquina, lectura, diagnosticos, pagina_monitoreo=None):
    """Tarjeta con semáforo y valores de una máquina.
    maquina: dict del backend (listar_maquinas) · lectura: dict de generar_lectura()."""
    codigo = maquina["codigo"]
    estado = estado_maquina(codigo, diagnosticos)
    problemas = hallazgos_de_maquina(codigo, diagnosticos)
    carga = lectura["corriente_a"] / maquina["corriente_nominal_a"] * 100
    with st.container(border=True):
        st.markdown(f"**{codigo} · {maquina['nombre']}**  \n"
                    f"<span style='opacity:.7'>{maquina['area']} · {maquina['potencia_kw']:g} kW</span>",
                    unsafe_allow_html=True)
        st.markdown(semaforo_html(estado), unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.markdown(f"**{lectura['potencia_activa_kw']:.1f}** kW  \n**{lectura['corriente_a']:.1f}** A")
        c2.markdown(f"cos φ **{lectura['factor_potencia']:.2f}**  \ncarga **{carga:.0f} %**")
        if problemas:
            st.caption(" · ".join(p["tipo_anomalia"] for p in problemas))
        else:
            st.caption("Sin problemas detectados")
        if pagina_monitoreo and st.button("Ver monitoreo", key=f"ver_{codigo}", width="stretch"):
            st.session_state["maquina_monitoreo"] = codigo
            st.switch_page(pagina_monitoreo)
