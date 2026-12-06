import math

from core.database import (
    listar_maquinas,
    guardar_analisis_completo,
    guardar_optimizacion,
    consultar_optimizaciones
)

from core.simulador import generar_lectura
from core.diagnostico import analizar_lectura
from core.optimizacion import generar_recomendaciones


def ejecutar_analisis(maquina_id, tipo_escenario="normal", duracion_h=1.0):
    """
    Ejecuta un an?lisis y guarda todos sus resultados
    en una ?nica transacci?n de base de datos.
    """

    if isinstance(maquina_id, bool) or not isinstance(maquina_id, int):
        raise ValueError("El ID de m?quina debe ser un n?mero entero.")

    if not isinstance(tipo_escenario, str) or not tipo_escenario.strip():
        raise ValueError("Debe especificar un escenario v?lido.")

    try:
        duracion_h = float(duracion_h)
    except (TypeError, ValueError):
        raise ValueError("La duraci?n debe ser num?rica.")

    if not math.isfinite(duracion_h) or duracion_h <= 0:
        raise ValueError("La duraci?n debe ser mayor que cero.")

    tipo_escenario = tipo_escenario.strip()

    maquinas = listar_maquinas(solo_activas=True)

    maquina = next(
        (m for m in maquinas if m["id"] == maquina_id),
        None
    )

    if maquina is None:
        raise ValueError("La m?quina no existe o est? desactivada.")

    # Primero calcular y diagnosticar sin guardar.
    lectura = generar_lectura(
        maquina,
        tipo_escenario,
        duracion_h
    )

    diagnosticos = analizar_lectura(maquina, lectura)

    # Guardar todo dentro de una ?nica transacci?n.
    guardado = guardar_analisis_completo(
        maquina_id=maquina_id,
        tipo_escenario=tipo_escenario,
        lectura=lectura,
        diagnosticos=diagnosticos,
        nombre_escenario=(
            f"Simulaci?n: {maquina['nombre']} - {tipo_escenario}"
        ),
        descripcion="Escenario generado por PICOFF"
    )

    diagnosticos_guardados = []

    for diagnostico, diagnostico_id in zip(
        diagnosticos,
        guardado["diagnosticos_ids"]
    ):
        diagnosticos_guardados.append({
            "id": diagnostico_id,
            **diagnostico
        })

    return {
        "estado": "completado",
        "origen_dato": lectura.get("origen_dato", "simulado"),
        "maquina": {
            "id": maquina["id"],
            "codigo": maquina["codigo"],
            "nombre": maquina["nombre"]
        },
        "escenario": {
            "id": guardado["escenario_id"],
            "tipo": tipo_escenario,
            "duracion_h": duracion_h
        },
        "lectura": {
            "id": guardado["lectura_id"],
            **lectura
        },
        "diagnosticos": diagnosticos_guardados,
        "cantidad_anomalias": guardado["cantidad_anomalias"],
        "advertencias": lectura.get("advertencias", [])
    }


def ejecutar_optimizacion(escenario_id, parametros):
    """
    Calcula recomendaciones energ?ticas y las guarda
    asociadas a un escenario existente.
    """

    if isinstance(escenario_id, bool) or not isinstance(escenario_id, int):
        raise ValueError("El ID de escenario debe ser entero.")

    if not isinstance(parametros, dict):
        raise ValueError("Los par?metros deben enviarse como diccionario.")

    resultado = generar_recomendaciones(**parametros)

    recomendaciones_guardadas = []

    for recomendacion in resultado["recomendaciones"]:
        optimizacion_id = guardar_optimizacion(
            escenario_id,
            recomendacion
        )

        recomendaciones_guardadas.append({
            "id": optimizacion_id,
            **recomendacion
        })

    return {
        **resultado,
        "escenario_id": escenario_id,
        "recomendaciones": recomendaciones_guardadas,
        "cantidad_recomendaciones": len(recomendaciones_guardadas)
    }


def consultar_historial_optimizaciones(escenario_id=None, limite=500):
    """Devuelve el historial de optimizaciones para la interfaz."""

    historial = consultar_optimizaciones(
        escenario_id=escenario_id,
        limite=limite
    )

    return {
        "estado": "completado",
        "cantidad": len(historial),
        "optimizaciones": historial
    }

from core.economia import calcular_factura, comparar_facturas

def calcular_estimacion_economica(parametros):
    """Calcula una estimación de factura con los parámetros ingresados."""

    if not isinstance(parametros, dict):
        raise ValueError("Los parámetros deben ser un diccionario.")

    resultado = calcular_factura(**parametros)

    return {
        "estado": "completado",
        "factura": resultado
    }


def calcular_estimacion_economica(parametros):
    """Calcula una estimación de factura con los parámetros ingresados."""

    if not isinstance(parametros, dict):
        raise ValueError("Los parámetros deben ser un diccionario.")

    resultado = calcular_factura(**parametros)

    return {
        "estado": "completado",
        "factura": resultado
    }


def comparar_escenarios_economicos(factura_antes, factura_despues):
    """Compara dos estimaciones económicas."""

    resultado = comparar_facturas(factura_antes, factura_despues)

    return {
        "estado": "completado",
        "comparacion": resultado
    }

