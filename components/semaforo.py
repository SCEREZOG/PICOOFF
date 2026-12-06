"""Semáforo de estado con los colores de la línea gráfica: Normal (verde),
Alerta (ámbar) y Crítico (rojo). Cada estado lleva su palabra, para que se
distinga sin depender solo del color. El estado sale del diagnóstico del
backend, así el semáforo y las alertas nunca se contradicen."""
from components.marca import ALERTA, CRITICO, NORMAL

COLORES = {"verde": NORMAL, "amarillo": ALERTA, "rojo": CRITICO}
TEXTOS = {"verde": "Normal", "amarillo": "Alerta", "rojo": "Crítico"}


def estado_de_severidad(severidad):
    return "rojo" if str(severidad).capitalize() == "Alta" else "amarillo"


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


def semaforo_html(estado, texto=None, tamano=None):
    """Estado como punto de color + palabra, para st.markdown(..., unsafe_allow_html=True)."""
    texto = TEXTOS[estado] if texto is None else texto
    escala = f' style="font-size:{tamano / 16:.2f}rem"' if tamano else ""
    return (f'<span class="pc-estado"{escala}><i style="background:{COLORES[estado]}"></i>'
            f'{texto}</span>')
