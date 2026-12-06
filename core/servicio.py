import math
import json
from pathlib import Path

from core.database import (
    listar_maquinas,
    guardar_analisis_completo,
    guardar_optimizaciones,
    consultar_optimizaciones,
    consultar_tarifa,
    consultar_tarifas,
    guardar_historial_economico
)

from core.simulador import generar_lectura, ficha
from core.diagnostico import analizar_lectura
from core.optimizacion import generar_recomendaciones


def ejecutar_analisis(maquina_id, tipo_escenario="normal", duracion_h=1.0, codigo_arduino=None):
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

    if codigo_arduino is not None:
        if isinstance(codigo_arduino, bool) or not isinstance(codigo_arduino, int):
            raise ValueError("El c?digo Arduino debe ser un n?mero entero.")
        if codigo_arduino not in (1, 2, 3, 4, 5):
            raise ValueError("C?digo Arduino inv?lido. Valores permitidos: 1 a 5.")

    maquinas = listar_maquinas(solo_activas=True)

    maquina = next(
        (m for m in maquinas if m["id"] == maquina_id),
        None
    )

    if maquina is None:
        raise ValueError("La m?quina no existe o est? desactivada.")

    # Adaptar una copia del registro al formato de ficha(), sin cambiar la BD.
    ruta_config = Path(__file__).resolve().parent.parent / "data" / "config.json"
    with ruta_config.open("r", encoding="utf-8") as archivo_config:
        config = json.load(archivo_config)
    ficha_normalizada = ficha({
        **maquina,
        "tension_v": maquina.get("tension_nominal_v"),
        "cos_phi": maquina.get("factor_potencia"),
        "frecuencia_hz": maquina.get("frecuencia_nominal_hz"),
    }, config)
    maquina_simulacion = {
        **maquina,
        "tension_nominal_v": ficha_normalizada["tension_nominal_v"],
        "corriente_nominal_a": ficha_normalizada["corriente_nominal_a"],
        "frecuencia_nominal_hz": ficha_normalizada["frecuencia_hz"],
        "factor_potencia": maquina.get("factor_potencia"),
    }

    # Primero calcular y diagnosticar sin guardar.
    lectura = generar_lectura(
        maquina_simulacion,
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
        descripcion="Escenario generado por PICOFF",
        codigo_arduino=codigo_arduino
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
            "duracion_h": duracion_h,
            "codigo_arduino": codigo_arduino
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

    ids = guardar_optimizaciones(escenario_id, resultado["recomendaciones"])
    recomendaciones_guardadas = [
        {"id": optimizacion_id, **recomendacion}
        for optimizacion_id, recomendacion in zip(ids, resultado["recomendaciones"])
    ]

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
    """Calcula y conserva una estimación junto con la tarifa seleccionada."""

    if not isinstance(parametros, dict):
        raise ValueError("Los parÃ¡metros deben ser un diccionario.")

    entrada = dict(parametros)
    tarifa_id = entrada.pop("tarifa_id", None)
    escenario_id = entrada.pop("escenario_id", None)
    maquina_ids = entrada.pop("maquina_ids", None)
    lectura_ids = entrada.pop("lectura_ids", None)
    fecha_periodo = entrada.get("periodo") or entrada.pop("fecha_calculo", None)
    tarifa = None
    faltantes = []
    if tarifa_id is not None:
        tarifa = consultar_tarifa(tarifa_id)
        if tarifa is None:
            faltantes.append("tarifa_no_encontrada")
    elif any(entrada.get(k) for k in ("empresa", "distribuidora", "categoria", "nivel_tension")):
        candidatos = consultar_tarifas(
            empresa=entrada.get("empresa"), distribuidora=entrada.get("distribuidora"),
            categoria=entrada.get("categoria"), nivel_tension=entrada.get("nivel_tension"),
            fecha=fecha_periodo, incluir_vencidas=True
        )
        if candidatos:
            from datetime import date
            fecha_consulta = date.fromisoformat(fecha_periodo).isoformat() if fecha_periodo else date.today().isoformat()
            vigentes = [t for t in candidatos if t["vigencia_desde"] <= fecha_consulta and (not t["vigencia_hasta"] or t["vigencia_hasta"] >= fecha_consulta)]
            tarifa = vigentes[0] if vigentes else candidatos[0]
        else:
            faltantes.append("tarifa_no_registrada")
    if tarifa:
        from datetime import date
        fecha_vigencia = date.fromisoformat(fecha_periodo).isoformat() if fecha_periodo else date.today().isoformat()
        if tarifa["vigencia_desde"] > fecha_vigencia or (tarifa["vigencia_hasta"] and tarifa["vigencia_hasta"] < fecha_vigencia):
            faltantes.append("tarifa_vencida_o_fuera_de_vigencia")
        if not tarifa.get("verificada"):
            faltantes.append("fuente_tarifaria_no_verificada")
        if not tarifa.get("activa"):
            faltantes.append("tarifa_inactiva")
    entrada.pop("empresa", None); entrada.pop("distribuidora", None)
    entrada.pop("categoria", None); entrada.pop("nivel_tension", None)
    resultado = calcular_factura(**entrada, tarifa=tarifa, conceptos_faltantes=faltantes)
    historial_id = guardar_historial_economico(tarifa["id"] if tarifa else None, parametros, resultado)

    return {
        "estado": "completado",
        "factura": resultado,
        "historial_id": historial_id,
        "referencias": {"escenario_id": escenario_id, "maquina_ids": maquina_ids,
                        "lectura_ids": lectura_ids},
    }




def comparar_escenarios_economicos(factura_antes, factura_despues):
    """Compara dos estimaciones econÃ³micas."""

    resultado = comparar_facturas(factura_antes, factura_despues)

    return {
        "estado": "completado",
        "comparacion": resultado
    }

def ejecutar_analisis_arduino(arduino, maquina_id, duracion_h=1.0):
    """
    Lee una selecci?n nueva del Arduino y ejecuta su an?lisis.
    Si no hay una selecci?n nueva, no guarda ning?n registro.
    """

    from core.arduino import ArduinoPICOFF

    if not isinstance(arduino, ArduinoPICOFF):
        raise ValueError("Debe proporcionar una instancia de ArduinoPICOFF.")

    seleccion = arduino.leer_mensaje()

    if seleccion is None:
        return {
            "estado": "sin_seleccion_nueva",
            "mensaje": "No se recibi? un cambio de escenario."
        }

    if isinstance(maquina_id, str):
        codigo_maquina = maquina_id.strip()
        maquina = next((m for m in listar_maquinas(solo_activas=True) if m["codigo"] == codigo_maquina), None)
        if maquina is None:
            raise ValueError("El código de máquina no existe o está desactivado.")
        maquina_id = maquina["id"]

    resultado = ejecutar_analisis(
        maquina_id=maquina_id,
        tipo_escenario=seleccion["tipo_escenario"],
        duracion_h=duracion_h,
        codigo_arduino=seleccion["codigo_arduino"]
    )

    resultado["origen_seleccion"] = "arduino"
    resultado["advertencias"].append(
        "Arduino seleccionó un escenario por puerto serial; las variables eléctricas de esta ejecución fueron generadas por el simulador. No se recibieron mediciones de sensores."
    )

    return resultado

