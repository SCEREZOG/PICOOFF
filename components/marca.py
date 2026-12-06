"""Identidad visual de PICOFF (línea gráfica v1): colores, símbolo y logotipo.

El símbolo es un botón de encendido cuyo trazo central es un pico de demanda;
el pico aparece recortado por una línea amarilla: la demanda aplanada que el
sistema logra al escalonar los arranques.
"""
from pathlib import Path

GRAFITO = "#12161C"
AMARILLO = "#FFB703"
AMBAR = "#B45309"          # amarillo sobre fondo claro (texto)
AZUL = "#2563EB"
NIEBLA = "#F5F7FA"
BORDE = "#E3E8EF"
GRIS = "#5B6577"
GRIS_CLARO = "#8B95A5"

NORMAL = "#16A34A"
ALERTA = "#F59E0B"
CRITICO = "#DC2626"

ESLOGAN = "Apaga los picos, enciende el ahorro."
LEMA = "Monitorea · Diagnostica · Optimiza"

CARPETA = Path(__file__).resolve().parent.parent / "marca"


def simbolo_svg(trazo=GRAFITO, punta=GRIS_CLARO, tamano=None):
    """Símbolo en SVG. trazo: color del botón (grafito en fondo claro,
    blanco en fondo oscuro); punta: el pico recortado, punteado."""
    medida = f' width="{tamano}" height="{tamano}"' if tamano else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"{medida} role="img" aria-label="PICOFF">'
        f'<path d="M19.1 22.7 A20 20 0 1 0 44.9 22.7" fill="none" stroke="{trazo}" '
        f'stroke-width="4.8" stroke-linecap="round"/>'
        f'<path d="M22 33.6 L26.9 21.8 M42 33.6 L37.1 21.8" fill="none" stroke="{trazo}" '
        f'stroke-width="4.8" stroke-linecap="round"/>'
        f'<path d="M28.3 16.2 L32 9.6 L35.7 16.2" fill="none" stroke="{punta}" stroke-width="2.4" '
        f'stroke-linecap="round" stroke-dasharray="2.6 2.4"/>'
        f'<line x1="22.6" y1="19.4" x2="41.4" y2="19.4" stroke="{AMARILLO}" stroke-width="4.6" '
        f'stroke-linecap="round"/>'
        f'</svg>'
    )


def logotipo_html(oscuro=False, tamano=34):
    """Símbolo + PICOFF. En fondo oscuro: PIC blanco y OFF amarillo;
    en fondo claro: PIC grafito y OFF ámbar oscuro."""
    trazo, pic, off = ("#FFFFFF", "#FFFFFF", AMARILLO) if oscuro else (GRAFITO, GRAFITO, AMBAR)
    return (
        f'<div style="display:flex;align-items:center;gap:10px;">'
        f'{simbolo_svg(trazo=trazo, tamano=tamano)}'
        f'<span style="font-family:\'Space Grotesk\',sans-serif;font-weight:700;'
        f'font-size:{tamano * 0.82:.0f}px;letter-spacing:-0.02em;line-height:1;">'
        f'<span style="color:{pic}">PIC</span><span style="color:{off}">OFF</span></span></div>'
    )


def guardar_archivos():
    """Escribe marca/simbolo.svg (fondo claro) y marca/simbolo_oscuro.svg
    (fondo oscuro) para el ícono de la pestaña y el encabezado."""
    CARPETA.mkdir(exist_ok=True)
    (CARPETA / "simbolo.svg").write_text(simbolo_svg(), encoding="utf-8")
    (CARPETA / "simbolo_oscuro.svg").write_text(simbolo_svg(trazo="#FFFFFF", punta=GRIS), encoding="utf-8")


if __name__ == "__main__":
    guardar_archivos()
    print(f"Símbolos guardados en {CARPETA}")
