"""Semáforo de estado: verde (sin problemas), amarillo (severidad media)
y rojo (severidad alta). El color sale del diagnóstico del backend, no de una
regla aparte, así el semáforo y las alertas nunca se contradicen."""

COLORES = {"verde": "#2E9D57", "amarillo": "#E0A800", "rojo": "#C62828"}
TEXTOS = {"verde": "Normal", "amarillo": "Atención", "rojo": "Crítico"}


def _estado_por_severidades(severidades):
    severidades = {str(s).capitalize() for s in severidades}
    if "Alta" in severidades:
        return "rojo"
    if severidades:                     # Media o Baja
        return "amarillo"
    return "verde"


def hallazgos_de_maquina(codigo, diagnosticos):
    """Diagnósticos de una máquina (por su código, por ejemplo "M3")."""
    return [d for d in diagnosticos if d.get("maquina_codigo") == codigo]


def estado_maquina(codigo, diagnosticos):
    return _estado_por_severidades({d["severidad"] for d in hallazgos_de_maquina(codigo, diagnosticos)})


def estado_planta(diagnosticos):
    """El peor estado entre todas las máquinas."""
    return _estado_por_severidades({d["severidad"] for d in diagnosticos})


def semaforo_html(estado, texto=None, tamano=14):
    """Círculo de color con su texto, para usar dentro de st.markdown(..., unsafe_allow_html=True)."""
    texto = TEXTOS[estado] if texto is None else texto
    return (f'<span style="display:inline-flex;align-items:center;gap:6px;">'
            f'<span style="width:{tamano}px;height:{tamano}px;border-radius:50%;'
            f'background:{COLORES[estado]};display:inline-block;"></span>'
            f'<span style="color:{COLORES[estado]};font-weight:600;">{texto}</span></span>')
