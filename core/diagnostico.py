import math


def analizar_lectura(maquina, lectura, limites=None):
    """
    Detecta anomal?as el?ctricas mediante reglas configurables.
    Los resultados son diagn?sticos preliminares, no certificaciones
    de fallas ni mediciones reales.
    """

    configuracion = {
        "tension_min_pct": 0.90,
        "tension_max_pct": 1.10,
        "desviacion_frecuencia_hz": 1.0,
        "factor_potencia_min": 0.85,
        "sobrecorriente_media_pct": 1.00,
        "sobrecorriente_alta_pct": 1.20
    }

    if limites:
        configuracion.update(limites)

    diagnosticos = []

    def numero(valor):
        if valor is None:
            return None
        resultado = float(valor)
        if not math.isfinite(resultado):
            raise ValueError("Se encontr? un valor num?rico no v?lido.")
        return resultado

    def agregar(tipo, severidad, variable, detectado,
                referencia, causa, recomendacion):

        diagnosticos.append({
            "tipo_anomalia": tipo,
            "severidad": severidad,
            "variable_afectada": variable,
            "valor_detectado": detectado,
            "valor_referencia": referencia,
            "causa_probable": causa,
            "recomendacion": recomendacion,
            "impacto_estimado_bs": None
        })

    # Corriente de operaci?n
    corriente = numero(lectura.get("corriente_a"))
    nominal = numero(maquina.get("corriente_nominal_a"))

    if corriente is not None and nominal is not None and nominal > 0:
        if corriente > nominal * configuracion["sobrecorriente_media_pct"]:
            severidad = (
                "Alta"
                if corriente >= nominal * configuracion["sobrecorriente_alta_pct"]
                else "Media"
            )

            agregar(
                "Sobrecorriente",
                severidad,
                "Corriente",
                corriente,
                nominal,
                "Posible sobrecarga o condici?n anormal de operaci?n",
                "Revisar carga, motor y alimentaci?n el?ctrica"
            )

    # Corriente de arranque
    corriente_arranque = numero(
        lectura.get("corriente_arranque_a")
    )
    factor_min = numero(maquina.get("factor_arranque_min"))
    factor_max = numero(maquina.get("factor_arranque_max"))

    if corriente_arranque is not None and nominal is not None and nominal > 0:
        if factor_min is not None and factor_max is not None:
            if factor_min <= 0 or factor_max < factor_min:
                raise ValueError("Rango de arranque configurado incorrectamente.")

            factor_detectado = corriente_arranque / nominal

            if factor_detectado < factor_min or factor_detectado > factor_max:
                agregar(
                    "Corriente de arranque fuera de rango",
                    "Alta" if factor_detectado > factor_max * 1.20 else "Media",
                    "Corriente de arranque",
                    round(factor_detectado, 2),
                    f"{factor_min:.2f} - {factor_max:.2f} veces la nominal",
                    "La corriente de arranque simulada est? fuera del rango configurado",
                    "Verificar m?todo de arranque, par?metros del motor y protecciones"
                )

    # Tensi?n
    tension = numero(lectura.get("tension_v"))
    tension_nominal = numero(maquina.get("tension_nominal_v"))

    if tension is not None and tension_nominal is not None and tension_nominal > 0:
        minimo = tension_nominal * configuracion["tension_min_pct"]
        maximo = tension_nominal * configuracion["tension_max_pct"]

        if tension < minimo or tension > maximo:
            severidad = (
                "Alta"
                if tension < tension_nominal * 0.85
                or tension > tension_nominal * 1.15
                else "Media"
            )

            agregar(
                "Tensi?n fuera de rango",
                severidad,
                "Tensi?n",
                tension,
                f"{minimo:.2f} - {maximo:.2f} V",
                "Posible problema en la alimentaci?n el?ctrica",
                "Revisar tensi?n, conexiones y protecciones"
            )

    # Frecuencia
    frecuencia = numero(lectura.get("frecuencia_hz"))
    frecuencia_nominal = numero(
        maquina.get("frecuencia_nominal_hz")
    )

    if frecuencia is not None and frecuencia_nominal is not None:
        desviacion = float(configuracion["desviacion_frecuencia_hz"])

        if desviacion < 0:
            raise ValueError("La desviaci?n de frecuencia no puede ser negativa.")

        minimo = frecuencia_nominal - desviacion
        maximo = frecuencia_nominal + desviacion

        if frecuencia < minimo or frecuencia > maximo:
            severidad = (
                "Alta"
                if abs(frecuencia - frecuencia_nominal) > 2
                else "Media"
            )

            agregar(
                "Frecuencia fuera de rango",
                severidad,
                "Frecuencia",
                frecuencia,
                f"{minimo:.2f} - {maximo:.2f} Hz",
                "Posible variaci?n en la frecuencia de alimentaci?n",
                "Verificar frecuencia de suministro y sistema el?ctrico"
            )

    # Factor de potencia
    fp = numero(lectura.get("factor_potencia"))

    if fp is not None:
        if not 0 < fp <= 1:
            raise ValueError("El factor de potencia debe estar entre 0 y 1.")

        minimo = float(configuracion["factor_potencia_min"])

        if fp < minimo:
            severidad = "Alta" if fp < 0.70 else "Media"

            agregar(
                "Factor de potencia bajo",
                severidad,
                "Factor de potencia",
                fp,
                minimo,
                "Posible presencia elevada de potencia reactiva",
                "Evaluar las cargas y estudiar la compensaci?n reactiva"
            )

    return diagnosticos
