"""Semáforo de estado: verde (sin problemas), amarillo (severidad media)
y rojo (severidad alta). El color sale del diagnóstico, no de una regla aparte,
así el semáforo y las alertas nunca se contradicen."""

COLORES = {"verde": "#2E9D57", "amarillo": "#E0A800", "rojo": "#C62828"}
TEXTOS = {"verde": "Normal", "amarillo": "Atención", "rojo": "Crítico"}


def _estado_por_severidades(severidades):
    if "Alta" in severidades:
        return "rojo"
    if severidades:                     # Media o Baja
        return "amarillo"
    return "verde"


def hallazgos_de_maquina(id_maquina, hallazgos):
    """Hallazgos de una máquina. El diagnóstico las nombra "M3 Ventilador...",
    por eso se compara el primer bloque del texto con el id."""
    return [h for h in hallazgos if h["maquina"].split(" ", 1)[0] == id_maquina]


def estado_maquina(id_maquina, hallazgos):
    return _estado_por_severidades({h["severidad"] for h in hallazgos_de_maquina(id_maquina, hallazgos)})


def estado_planta(hallazgos):
    """El peor estado entre todos los hallazgos (de planta y de máquinas)."""
    return _estado_por_severidades({h["severidad"] for h in hallazgos})


def semaforo_html(estado, texto=None, tamano=14):
    """Círculo de color con su texto, para usar dentro de st.markdown(..., unsafe_allow_html=True)."""
    texto = TEXTOS[estado] if texto is None else texto
    return (f'<span style="display:inline-flex;align-items:center;gap:6px;">'
            f'<span style="width:{tamano}px;height:{tamano}px;border-radius:50%;'
            f'background:{COLORES[estado]};display:inline-block;"></span>'
            f'<span style="color:{COLORES[estado]};font-weight:600;">{texto}</span></span>')
