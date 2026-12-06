"""Piezas visuales reutilizables: encabezado de página, franja del escenario
activo, caja de diagnóstico, tarjeta de medición y tarjeta de máquina."""
from html import escape

import streamlit as st

from components.semaforo import (COLORES, estado_de_severidad, estado_maquina, hallazgos_de_maquina,
                                 semaforo_html)


def encabezado(titulo, subtitulo=None, estado=None):
    """Título de la página con su bajada; a la derecha, opcional, el estado de la planta."""
    derecha = (f'<div class="pc-head-der">Estado de la planta{semaforo_html(estado)}</div>'
               if estado else "")
    sub = f'<div class="pc-sub">{escape(subtitulo)}</div>' if subtitulo else ""
    st.markdown(f'<div class="pc-head"><div><h1>{escape(titulo)}</h1>{sub}</div>{derecha}</div>',
                unsafe_allow_html=True)


def banner_escenario(escenario, registro=None):
    """Franja con el escenario activo, de dónde salió (barra lateral o DIP
    switch) y la aclaración de que la lectura es simulada."""
    if escenario["maquina"] is None:
        texto, estado, clase = "Operación normal", "verde", ""
    else:
        texto, estado, clase = f"{escenario['nombre']} en {escenario['maquina']}", "rojo", " pc-anomalia"
    if escenario.get("origen") == "arduino":
        codigo = escenario.get("codigo_arduino")
        origen = "DIP switch" + (f" (código {codigo})" if codigo else "")
    else:
        origen = "Selección manual"
    detalle = f"{origen} · lectura simulada"
    if registro:
        detalle += f' · guardado como escenario #{registro["escenario"]["id"]}'
    st.markdown(
        f'<div class="pc-escenario{clase}">{semaforo_html(estado, "")}'
        f'<span>Escenario: <b>{escape(texto)}</b></span>'
        f'<span class="pc-reg">{escape(detalle)}</span></div>', unsafe_allow_html=True)


def _num(valor, decimales=2):
    """Valores del diagnóstico: números con formato, textos tal cual."""
    if isinstance(valor, (int, float)):
        return f"{valor:,.{decimales}f}"
    return "—" if valor is None else escape(str(valor))


def caja_diagnostico(d, con_maquina=True):
    """Un diagnóstico del backend: anomalía, valores, causa y recomendación."""
    estado = estado_de_severidad(d["severidad"])
    maquina = (f'<span class="pc-maq">{escape(d["maquina_codigo"])} · {escape(d["maquina"])}</span>'
               if con_maquina else "")
    st.markdown(
        f'<div class="pc-diag">'
        f'<div class="pc-cab">{semaforo_html(estado)}<span class="pc-tit">{escape(d["tipo_anomalia"])}</span>'
        f'{maquina}</div>'
        f'<div class="pc-val">{escape(str(d["variable_afectada"]))} <b>{_num(d["valor_detectado"])}</b>'
        f' · referencia {_num(d["valor_referencia"])}</div>'
        f'<div class="pc-cols"><div><span>Causa probable</span>{escape(d["causa_probable"] or "—")}</div>'
        f'<div><span>Recomendación</span>{escape(d["recomendacion"])}</div></div>'
        f'</div>', unsafe_allow_html=True)


TINTE_ZONA = {"verde": "#D1F0DC", "amarillo": "#FBE7B5", "rojo": "#F9D0D0"}


def medidor_html(titulo, valor, unidad, minimo, maximo, tramos, nominal, decimales=1):
    """Tarjeta de medición: cifra grande, estado y una barra con zonas
    (verde/amarillo/rojo) donde un punto marca el valor y una raya el nominal.
    tramos: lista de (hasta, estado) en orden creciente; el último llega a maximo."""
    def pos(x):
        return max(0.0, min(100.0, (x - minimo) / (maximo - minimo) * 100))

    desde, segmentos, candidatos = minimo, "", []
    for hasta, est in tramos:
        segmentos += f'<span style="width:{pos(hasta) - pos(desde):.2f}%;background:{TINTE_ZONA[est]}"></span>'
        if (desde <= valor or desde == minimo) and valor <= hasta:
            candidatos.append(est)
        desde = hasta
    # justo en un límite cuenta la zona mejor, como en core/diagnostico (> y <, no >=)
    estado = min(candidatos or [tramos[-1][1]], key=["verde", "amarillo", "rojo"].index)
    dif = valor - nominal
    pct = f" ({dif / nominal * 100:+.0f} %)" if nominal and unidad in ("V", "A") else ""
    st.markdown(
        f'<div class="pc-med" style="--c:{COLORES[estado]}">'
        f'<div class="pc-medcab"><span class="pc-medtit">{escape(titulo)}</span>{semaforo_html(estado)}</div>'
        f'<div class="pc-medval">{valor:,.{decimales}f}<small>{escape(unidad)}</small></div>'
        f'<div class="pc-meddif">{dif:+,.{decimales}f} {escape(unidad)}{pct} frente al nominal</div>'
        f'<div class="pc-zonas">{segmentos}'
        f'<i class="pc-nom" style="left:{pos(nominal):.2f}%"></i>'
        f'<i class="pc-pos" style="left:{pos(valor):.2f}%"></i></div>'
        f'<div class="pc-escala"><span>{minimo:,.{decimales}f}</span>'
        f'<span>nominal {nominal:,.{decimales}f}</span><span>{maximo:,.{decimales}f}</span></div>'
        f'</div>', unsafe_allow_html=True)


def tarjeta_maquina(maquina, lectura, diagnosticos, pagina_monitoreo=None):
    """Tarjeta con estado, potencia y carga de una máquina.
    maquina: dict del backend (listar_maquinas) · lectura: dict de generar_lectura()."""
    codigo = maquina["codigo"]
    estado = estado_maquina(codigo, diagnosticos)
    problemas = hallazgos_de_maquina(codigo, diagnosticos)
    carga = lectura["corriente_a"] / maquina["corriente_nominal_a"] * 100
    color_barra = "#9AA3AF" if estado == "verde" else COLORES[estado]   # color solo si hay algo que ver
    nombre = f'{codigo} · {maquina["nombre"]}'
    with st.container(border=True):
        st.markdown(
            f'<div class="pc-maqcab"><div class="pc-maqtit" title="{escape(nombre)}">{escape(nombre)}</div>'
            f'{semaforo_html(estado)}</div>'
            f'<div class="pc-maqsub">{escape(maquina["area"])} · {maquina["potencia_kw"]:g} kW de placa</div>'
            f'<div class="pc-cifra">{lectura["potencia_activa_kw"]:.1f}<small>kW</small></div>'
            f'<div class="pc-datos"><span><b>{lectura["corriente_a"]:.1f}</b> A</span>'
            f'<span>cos φ <b>{lectura["factor_potencia"]:.2f}</b></span>'
            f'<span>carga <b>{carga:.0f} %</b></span></div>'
            f'<div class="pc-barra"><div style="width:{min(carga, 100):.0f}%;background:{color_barra}"></div></div>'
            f'<div class="pc-problemas">{escape(" · ".join(p["tipo_anomalia"] for p in problemas)) or "Sin problemas"}</div>',
            unsafe_allow_html=True)
        if pagina_monitoreo and st.button("Ver monitoreo →", key=f"ver_{codigo}", type="tertiary"):
            st.session_state["maquina_monitoreo"] = codigo
            st.switch_page(pagina_monitoreo)
