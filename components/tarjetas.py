"""Piezas visuales reutilizables: encabezado de página, escenario activo y
tarjeta de máquina."""
import streamlit as st

from components.semaforo import estado_maquina, hallazgos_de_maquina, semaforo_html


def encabezado(titulo, subtitulo=None):
    st.title(titulo)
    st.caption(subtitulo or "PICOFF · Monitoreo, diagnóstico y ahorro eléctrico · datos simulados")


def banner_escenario(fallas):
    """Muestra qué escenario está activo. Hoy viene de la barra lateral;
    con el Arduino vendrá del DIP switch y se verá igual."""
    if not fallas:
        st.success("**Escenario activo:** operación normal")
        return
    partes = []
    if fallas.get("vacio"):
        partes.append(f"motor en vacío ({fallas['vacio']})")
    if fallas.get("sobrecorriente"):
        partes.append(f"sobrecorriente ({fallas['sobrecorriente']})")
    if fallas.get("caida_tension"):
        partes.append("caída de tensión en la red")
    st.warning("**Escenario activo:** " + ", ".join(partes))


def tarjeta_maquina(maquina, lectura, ficha, hallazgos, pagina_monitoreo=None):
    """Tarjeta con semáforo y valores actuales de una máquina.
    maquina: fila de maquinas.csv · lectura: fila del último segundo ·
    ficha: dict de core.simulador.ficha()."""
    estado = estado_maquina(maquina["id"], hallazgos)
    problemas = hallazgos_de_maquina(maquina["id"], hallazgos)
    carga = lectura["corriente_a"] / ficha["corriente_nominal_a"] * 100
    with st.container(border=True):
        st.markdown(f"**{maquina['id']} · {maquina['nombre']}**  \n"
                    f"<span style='opacity:.7'>{maquina['area']} · {maquina['potencia_kw']:g} kW</span>",
                    unsafe_allow_html=True)
        st.markdown(semaforo_html(estado), unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.markdown(f"**{lectura['potencia_kw']:.1f}** kW  \n**{lectura['corriente_a']:.1f}** A")
        c2.markdown(f"cos φ **{lectura['cos_phi']:.2f}**  \ncarga **{carga:.0f} %**")
        if problemas:
            st.caption(" · ".join(p["problema"] for p in problemas))
        else:
            st.caption("Sin problemas detectados")
        if pagina_monitoreo and st.button("Ver monitoreo", key=f"ver_{maquina['id']}",
                                          width="stretch"):
            st.session_state["maquina_monitoreo"] = maquina["id"]
            st.switch_page(pagina_monitoreo)
