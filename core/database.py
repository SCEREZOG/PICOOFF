import sqlite3
import json
import math
import os
from pathlib import Path
from contextlib import contextmanager

RUTA_PROYECTO = Path(__file__).resolve().parent.parent
RUTA_BD = Path(os.environ.get("PICOFF_DB_PATH", RUTA_PROYECTO / "data" / "picoff.db")).expanduser()


@contextmanager
def conectar():
    RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(RUTA_BD)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    try:
        yield conexion
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def iniciar_bd(maquinas=None):
    with conectar() as db:
        db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE IF NOT EXISTS maquinas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT NOT NULL UNIQUE,
            nombre TEXT NOT NULL,
            area TEXT NOT NULL,
            tipo_equipo TEXT,
            limites_diagnostico_json TEXT NOT NULL DEFAULT '{}',
            funcion TEXT,
            potencia_kw REAL NOT NULL CHECK(potencia_kw > 0),
            tension_nominal_v REAL NOT NULL CHECK(tension_nominal_v > 0),
            fases INTEGER NOT NULL CHECK(fases IN (1, 3)),
            frecuencia_nominal_hz REAL NOT NULL DEFAULT 50,
            corriente_nominal_a REAL,
            factor_potencia REAL,
            eficiencia_pct REAL,
            tipo_arranque TEXT,
            horario_inicio TEXT,
            horario_fin TEXT,
            produccion_kg_h REAL,
            potencia_entrada_kw REAL,
            factor_arranque_min REAL,
            factor_arranque_max REAL,
            activa INTEGER NOT NULL DEFAULT 1 CHECK(activa IN (0, 1)),
            fecha_registro TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            fecha_actualizacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS escenarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            tipo TEXT NOT NULL,
            origen TEXT NOT NULL DEFAULT 'simulador',
            codigo_arduino TEXT,
            descripcion TEXT,
            fecha_inicio TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            fecha_fin TEXT,
            estado TEXT NOT NULL DEFAULT 'completado'
        );

        CREATE TABLE IF NOT EXISTS lecturas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            escenario_id INTEGER NOT NULL,
            maquina_id INTEGER NOT NULL,
            fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            origen_dato TEXT NOT NULL DEFAULT 'simulado',
            tension_v REAL,
            corriente_a REAL,
            corriente_arranque_a REAL,
            frecuencia_hz REAL,
            factor_potencia REAL,
            potencia_activa_kw REAL,
            potencia_aparente_kva REAL,
            potencia_reactiva_kvar REAL,
            energia_kwh REAL,
            produccion_ton REAL,
            FOREIGN KEY (escenario_id) REFERENCES escenarios(id),
            FOREIGN KEY (maquina_id) REFERENCES maquinas(id)
        );

        CREATE TABLE IF NOT EXISTS diagnosticos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            escenario_id INTEGER NOT NULL,
            maquina_id INTEGER NOT NULL,
            lectura_id INTEGER,
            tipo_anomalia TEXT NOT NULL,
            severidad TEXT NOT NULL,
            variable_afectada TEXT,
            valor_detectado REAL,
            valor_referencia REAL,
            unidad TEXT,
            detalle TEXT,
            causa_probable TEXT,
            recomendacion TEXT NOT NULL,
            impacto_estimado_bs REAL DEFAULT 0,
            fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (escenario_id) REFERENCES escenarios(id),
            FOREIGN KEY (maquina_id) REFERENCES maquinas(id),
            FOREIGN KEY (lectura_id) REFERENCES lecturas(id)
        );

        CREATE TABLE IF NOT EXISTS alertas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            diagnostico_id INTEGER NOT NULL,
            estado TEXT NOT NULL DEFAULT 'abierta',
            fecha_resolucion TEXT,
            observacion TEXT,
            FOREIGN KEY (diagnostico_id) REFERENCES diagnosticos(id)
        );

        CREATE TABLE IF NOT EXISTS optimizaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            escenario_id INTEGER NOT NULL,
            estrategia TEXT NOT NULL,
            demanda_antes_kw REAL,
            demanda_despues_kw REAL,
            energia_antes_kwh REAL,
            energia_despues_kwh REAL,
            ahorro_estimado_bs REAL DEFAULT 0,
            fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (escenario_id) REFERENCES escenarios(id)
        );

        CREATE TABLE IF NOT EXISTS tarifas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa TEXT NOT NULL,
            distribuidora TEXT NOT NULL,
            categoria TEXT NOT NULL,
            nivel_tension TEXT NOT NULL,
            vigencia_desde TEXT NOT NULL,
            vigencia_hasta TEXT,
            fuente TEXT NOT NULL,
            resolucion TEXT,
            verificada INTEGER NOT NULL DEFAULT 0 CHECK(verificada IN (0,1)),
            fecha_verificacion TEXT,
            conceptos_requeridos TEXT NOT NULL DEFAULT '[]',
            activa INTEGER NOT NULL DEFAULT 1 CHECK(activa IN (0,1)),
            fecha_registro TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK(vigencia_hasta IS NULL OR vigencia_hasta >= vigencia_desde)
        );

        CREATE TABLE IF NOT EXISTS conceptos_tarifa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarifa_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            nombre TEXT NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('energia','demanda','fijo','otro','impuesto')),
            base_calculo TEXT NOT NULL CHECK(base_calculo IN ('energia_kwh','demanda_kw','subtotal','periodo')),
            valor REAL NOT NULL CHECK(valor >= 0),
            unidad TEXT NOT NULL,
            incluido INTEGER NOT NULL DEFAULT 1 CHECK(incluido IN (0,1)),
            FOREIGN KEY(tarifa_id) REFERENCES tarifas(id),
            UNIQUE(tarifa_id, codigo)
        );

        CREATE TABLE IF NOT EXISTS historial_economico (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarifa_id INTEGER,
            fecha_calculo TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            parametros_json TEXT NOT NULL,
            resultado_json TEXT NOT NULL,
            estado TEXT NOT NULL CHECK(estado IN ('estimacion_parcial','estimacion')),
            FOREIGN KEY(tarifa_id) REFERENCES tarifas(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            aplicada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_lecturas_maquina_fecha
        ON lecturas(maquina_id, fecha_hora);

        CREATE INDEX IF NOT EXISTS idx_diagnosticos_maquina_fecha
        ON diagnosticos(maquina_id, fecha_hora);

        CREATE INDEX IF NOT EXISTS idx_escenarios_fecha
        ON escenarios(fecha_inicio);
        """)

        # Migraci?n segura para bases de datos existentes.
        columnas = {
            fila["name"]
            for fila in db.execute("PRAGMA table_info(maquinas)").fetchall()
        }

        nuevas_columnas = (
            "potencia_entrada_kw",
            "factor_arranque_min",
            "factor_arranque_max",
            "horas_operacion_dia"
        )

        for campo in nuevas_columnas:
            if campo not in columnas:
                db.execute(
                    f"ALTER TABLE maquinas ADD COLUMN {campo} REAL"
                )
        columnas_opt = {fila["name"] for fila in db.execute("PRAGMA table_info(optimizaciones)").fetchall()}
        if "metadatos_json" not in columnas_opt:
            db.execute("ALTER TABLE optimizaciones ADD COLUMN metadatos_json TEXT NOT NULL DEFAULT '{}' ")
        columnas_diag = {fila["name"] for fila in db.execute("PRAGMA table_info(diagnosticos)").fetchall()}
        if "detalle" not in columnas_diag:
            db.execute("ALTER TABLE diagnosticos ADD COLUMN detalle TEXT")
        if "unidad" not in columnas_diag:
            db.execute("ALTER TABLE diagnosticos ADD COLUMN unidad TEXT")
        if "tipo_equipo" not in columnas:
            db.execute("ALTER TABLE maquinas ADD COLUMN tipo_equipo TEXT")
        if "limites_diagnostico_json" not in columnas:
            db.execute("ALTER TABLE maquinas ADD COLUMN limites_diagnostico_json TEXT NOT NULL DEFAULT '{}' ")
        columnas_tarifa = {fila["name"] for fila in db.execute("PRAGMA table_info(tarifas)").fetchall()}
        if "fecha_verificacion" not in columnas_tarifa:
            db.execute("ALTER TABLE tarifas ADD COLUMN fecha_verificacion TEXT")
        db.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (1)")
        db.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (2)")
        db.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (3)")
        db.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (4)")
    # Compatibilidad con el catálogo CSV usado por el frontend legado:
    # se agregan solamente códigos ausentes y nunca se reemplazan fichas.
    if maquinas is not None:
        filas = maquinas.to_dict("records") if hasattr(maquinas, "to_dict") else list(maquinas)
        def valor(m, campo):
            v = m.get(campo)
            try:
                if isinstance(v, (float, int)) and math.isnan(float(v)):
                    return None
            except (TypeError, ValueError):
                pass
            return v
        for m in filas:
            codigo = str(m.get("id", "")).strip()
            if not codigo:
                continue
            with conectar() as db:
                existe = db.execute("SELECT 1 FROM maquinas WHERE codigo=?", (codigo,)).fetchone()
            if existe:
                continue
            fp = valor(m, "cos_phi")
            eficiencia = valor(m, "eficiencia_pct")
            factor = valor(m, "factor_arranque")
            registrar_maquina({
                "codigo": codigo, "nombre": m["nombre"], "area": m["area"],
                "funcion": valor(m, "funcion"), "potencia_kw": valor(m, "potencia_kw"),
                "tension_nominal_v": m["tension_v"], "fases": int(m["fases"]),
                "frecuencia_nominal_hz": valor(m, "frecuencia_hz") or 50,
                "factor_potencia": fp, "eficiencia_pct": eficiencia,
                "tipo_arranque": valor(m, "tipo_arranque"),
                "horario_inicio": valor(m, "horario_inicio"), "horario_fin": valor(m, "horario_fin"),
                "horas_operacion_dia": valor(m, "horas_dia"), "produccion_kg_h": valor(m, "produccion_kg_h"),
                "factor_arranque_min": factor, "factor_arranque_max": factor,
            })


def _validar_id(nombre, valor):
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise ValueError(f"El ID de {nombre} debe ser entero positivo.")


def _validar_datos_maquina(datos, parcial=False):
    if not isinstance(datos, dict):
        raise ValueError("Los datos de máquina deben ser un diccionario.")
    positivos = {"potencia_kw", "tension_nominal_v", "frecuencia_nominal_hz",
                 "corriente_nominal_a", "potencia_entrada_kw"}
    no_negativos = {"eficiencia_pct", "produccion_kg_h", "horas_operacion_dia"}
    for campo in positivos | no_negativos | {"factor_potencia", "factor_arranque_min", "factor_arranque_max"}:
        if parcial and campo in {"potencia_kw", "tension_nominal_v"} and campo in datos and datos[campo] is None:
            raise ValueError(f"{campo} no puede ser nulo.")
        if campo not in datos or datos[campo] is None:
            continue
        valor = datos[campo]
        if isinstance(valor, bool):
            raise ValueError(f"{campo} debe ser numérico.")
        try:
            numero = float(valor)
        except (TypeError, ValueError):
            raise ValueError(f"{campo} debe ser numérico.") from None
        if not math.isfinite(numero):
            raise ValueError(f"{campo} debe ser finito.")
        if numero < 0:
            raise ValueError(f"{campo} no puede ser negativo.")
        if campo in positivos and numero <= 0 or campo in no_negativos and numero < 0:
            raise ValueError(f"{campo} está fuera de rango.")
        if campo == "factor_potencia" and not 0 < numero <= 1:
            raise ValueError("El factor de potencia debe estar entre 0 y 1.")
        if campo == "eficiencia_pct" and numero > 100:
            raise ValueError("La eficiencia debe estar entre 0 y 100.")
        if campo == "horas_operacion_dia" and numero > 24:
            raise ValueError("Las horas de operación al día no pueden superar 24.")
        if campo.startswith("factor_arranque") and numero <= 0:
            raise ValueError("Los factores de arranque deben ser mayores que cero.")
    if "fases" in datos:
        fases = datos["fases"]
        if isinstance(fases, bool) or fases not in (1, 3):
            raise ValueError("Las fases deben ser 1 o 3.")
    minimo, maximo = datos.get("factor_arranque_min"), datos.get("factor_arranque_max")
    if minimo is not None and maximo is not None and float(maximo) < float(minimo):
        raise ValueError("El factor máximo de arranque no puede ser menor que el mínimo.")
    for campo in ("codigo", "nombre", "area", "tipo_arranque", "tipo_equipo"):
        if campo in datos and datos[campo] is not None and (not isinstance(datos[campo], str) or not datos[campo].strip()):
            raise ValueError(f"{campo} debe ser texto no vacío.")


def registrar_maquina(datos):
    if not isinstance(datos, dict):
        raise ValueError("Los datos de máquina deben ser un diccionario.")
    campos = (
        "codigo", "nombre", "area", "funcion", "potencia_kw",
        "tipo_equipo",
        "tension_nominal_v", "fases", "frecuencia_nominal_hz",
        "corriente_nominal_a", "factor_potencia", "eficiencia_pct",
        "tipo_arranque", "horario_inicio", "horario_fin",
        "produccion_kg_h", "potencia_entrada_kw",
        "factor_arranque_min", "factor_arranque_max", "horas_operacion_dia"
    )

    obligatorios = (
        "codigo", "nombre", "area", "potencia_kw",
        "tension_nominal_v", "fases"
    )

    faltantes = [
        campo for campo in obligatorios
        if datos.get(campo) is None
    ]

    if faltantes:
        raise ValueError(
            f"Faltan campos obligatorios: {', '.join(faltantes)}"
        )

    _validar_datos_maquina(datos)
    if not isinstance(datos.get("limites_diagnostico", {}), dict):
        raise ValueError("limites_diagnostico debe ser un diccionario.")

    campos = campos + ("limites_diagnostico_json",)
    valores = [datos.get(campo) for campo in campos[:-1]]
    valores.append(json.dumps(datos.get("limites_diagnostico", {}), ensure_ascii=False, allow_nan=False))

    with conectar() as db:
        cursor = db.execute(
            f"""
            INSERT INTO maquinas ({', '.join(campos)})
            VALUES ({', '.join('?' for _ in campos)})
            """,
            valores
        )
        return cursor.lastrowid


def actualizar_maquina(maquina_id, datos):
    _validar_id("máquina", maquina_id)
    if not isinstance(datos, dict):
        raise ValueError("Los cambios deben ser un diccionario.")
    campos_permitidos = (
        "codigo", "nombre", "area", "funcion", "potencia_kw",
        "tipo_equipo",
        "tension_nominal_v", "fases", "frecuencia_nominal_hz",
        "corriente_nominal_a", "factor_potencia", "eficiencia_pct",
        "tipo_arranque", "horario_inicio", "horario_fin",
        "produccion_kg_h", "potencia_entrada_kw",
        "factor_arranque_min", "factor_arranque_max", "horas_operacion_dia"
    )

    cambios = {
        campo: datos[campo]
        for campo in campos_permitidos
        if campo in datos
    }
    if "limites_diagnostico" in datos:
        if not isinstance(datos["limites_diagnostico"], dict):
            raise ValueError("limites_diagnostico debe ser un diccionario.")
        cambios["limites_diagnostico_json"] = json.dumps(datos["limites_diagnostico"], ensure_ascii=False, allow_nan=False)

    if not cambios:
        raise ValueError("No se proporcionaron campos para actualizar.")

    if isinstance(maquina_id, bool) or not isinstance(maquina_id, int):
        raise ValueError("El ID de máquina debe ser entero.")
    _validar_datos_maquina(cambios, parcial=True)

    asignaciones = ", ".join(
        f"{campo} = ?" for campo in cambios
    )

    with conectar() as db:
        cursor = db.execute(
            f"""
            UPDATE maquinas
            SET {asignaciones},
                fecha_actualizacion = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (*cambios.values(), maquina_id)
        )
        return cursor.rowcount > 0


def listar_maquinas(solo_activas=True):
    consulta = "SELECT * FROM maquinas"
    if solo_activas:
        consulta += " WHERE activa = 1"
    consulta += " ORDER BY nombre"

    with conectar() as db:
        resultados = [dict(fila) for fila in db.execute(consulta).fetchall()]
        for maquina in resultados:
            maquina["limites_diagnostico"] = json.loads(maquina.pop("limites_diagnostico_json", "{}"))
        return resultados


def desactivar_maquina(maquina_id):
    _validar_id("máquina", maquina_id)
    if isinstance(maquina_id, bool) or not isinstance(maquina_id, int):
        raise ValueError("El ID de máquina debe ser entero.")
    with conectar() as db:
        cursor = db.execute(
            """
            UPDATE maquinas
            SET activa = 0, fecha_actualizacion = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (maquina_id,)
        )
        return cursor.rowcount > 0


def registrar_escenario(nombre, tipo, origen="simulador",
                        codigo_arduino=None, descripcion=None):
    if not isinstance(nombre, str) or not nombre.strip() or not isinstance(tipo, str) or not tipo.strip():
        raise ValueError("El escenario necesita nombre y tipo no vacíos.")
    if origen not in ("simulador", "arduino", "sensor", "mixto"):
        raise ValueError("Origen de escenario no reconocido.")
    with conectar() as db:
        cursor = db.execute(
            """
            INSERT INTO escenarios
            (nombre, tipo, origen, codigo_arduino, descripcion)
            VALUES (?, ?, ?, ?, ?)
            """,
            (nombre, tipo, origen, codigo_arduino, descripcion)
        )
        return cursor.lastrowid


def guardar_lectura(escenario_id, maquina_id, datos):
    _validar_id("escenario", escenario_id)
    _validar_id("máquina", maquina_id)
    if not isinstance(datos, dict):
        raise ValueError("La lectura debe ser un diccionario.")
    campos = (
        "origen_dato",
        "tension_v", "corriente_a", "corriente_arranque_a",
        "frecuencia_hz", "factor_potencia", "potencia_activa_kw",
        "potencia_aparente_kva", "potencia_reactiva_kvar",
        "energia_kwh", "produccion_ton"
    )

    origen = datos.get("origen_dato", "simulado")

    if origen not in ("simulado", "real"):
        raise ValueError("El origen debe ser 'simulado' o 'real'.")

    _validar_valores_lectura(datos)

    valores = [origen] + [
        datos.get(campo) for campo in campos[1:]
    ]

    with conectar() as db:
        cursor = db.execute(
            f"""
            INSERT INTO lecturas
            (escenario_id, maquina_id, {', '.join(campos)})
            VALUES (?, ?, {', '.join('?' for _ in campos)})
            """,
            (escenario_id, maquina_id, *valores)
        )
        return cursor.lastrowid


def guardar_diagnostico(escenario_id, maquina_id, datos,
                        lectura_id=None):
    _validar_id("escenario", escenario_id)
    _validar_id("máquina", maquina_id)
    if lectura_id is not None:
        _validar_id("lectura", lectura_id)
    if not isinstance(datos, dict):
        raise ValueError("El diagnóstico debe ser un diccionario.")
    campos = (
        "tipo_anomalia", "severidad", "variable_afectada",
        "valor_detectado", "valor_referencia", "unidad", "detalle", "causa_probable",
        "recomendacion", "impacto_estimado_bs"
    )
    valores = [datos.get(campo) for campo in campos]

    with conectar() as db:
        cursor = db.execute(
            f"""
            INSERT INTO diagnosticos
            (escenario_id, maquina_id, lectura_id, {', '.join(campos)})
            VALUES (?, ?, ?, {', '.join('?' for _ in campos)})
            """,
            (escenario_id, maquina_id, lectura_id, *valores)
        )

        diagnostico_id = cursor.lastrowid

        db.execute(
            "INSERT INTO alertas (diagnostico_id) VALUES (?)",
            (diagnostico_id,)
        )

        return diagnostico_id

def consultar_historial(maquina_id=None, limite=500):
    if isinstance(limite, bool) or not isinstance(limite, int) or limite <= 0:
        raise ValueError("El límite debe ser entero positivo.")
    if maquina_id is not None:
        _validar_id("máquina", maquina_id)
    consulta = """
        SELECT l.*, m.codigo, m.nombre AS maquina,
               e.nombre AS escenario, e.origen
        FROM lecturas l
        JOIN maquinas m ON m.id = l.maquina_id
        JOIN escenarios e ON e.id = l.escenario_id
    """
    parametros = []

    if maquina_id is not None:
        consulta += " WHERE l.maquina_id = ?"
        parametros.append(maquina_id)

    consulta += " ORDER BY l.fecha_hora DESC LIMIT ?"
    parametros.append(limite)

    with conectar() as db:
        return [dict(fila) for fila in
                db.execute(consulta, parametros).fetchall()]


if __name__ == "__main__":
    iniciar_bd()
    print(f"Base de datos inicializada: {RUTA_BD}")

def guardar_analisis_completo(
    maquina_id,
    tipo_escenario,
    lectura,
    diagnosticos,
    nombre_escenario,
    descripcion=None,
    codigo_arduino=None
):
    """
    Guarda escenario, lectura, diagn?sticos y alertas
    dentro de una ?nica transacci?n SQLite.

    Si una operaci?n falla, se revierten todas.
    """

    _validar_id("máquina", maquina_id)
    if not isinstance(lectura, dict) or not isinstance(diagnosticos, list):
        raise ValueError("La lectura y los diagnósticos deben tener formato válido.")
    if not isinstance(tipo_escenario, str) or not tipo_escenario.strip() or not isinstance(nombre_escenario, str) or not nombre_escenario.strip():
        raise ValueError("El escenario necesita tipo y nombre no vacíos.")
    origen = lectura.get("origen_dato", "simulado")

    if origen not in ("simulado", "real"):
        raise ValueError("El origen debe ser 'simulado' o 'real'.")
    _validar_valores_lectura(lectura)

    campos_lectura = (
        "origen_dato",
        "tension_v",
        "corriente_a",
        "corriente_arranque_a",
        "frecuencia_hz",
        "factor_potencia",
        "potencia_activa_kw",
        "potencia_aparente_kva",
        "potencia_reactiva_kvar",
        "energia_kwh",
        "produccion_ton"
    )

    valores_lectura = [origen] + [
        lectura.get(campo) for campo in campos_lectura[1:]
    ]

    ids_diagnosticos = []

    with conectar() as db:

        # 1. Registrar escenario.
        cursor = db.execute(
            """
            INSERT INTO escenarios
            (nombre, tipo, origen, codigo_arduino, descripcion)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                nombre_escenario,
                tipo_escenario,
                origen,
                codigo_arduino,
                descripcion
            )
        )
        escenario_id = cursor.lastrowid

        # 2. Registrar lectura.
        cursor = db.execute(
            f"""
            INSERT INTO lecturas
            (escenario_id, maquina_id, {', '.join(campos_lectura)})
            VALUES (?, ?, {', '.join('?' for _ in campos_lectura)})
            """,
            (escenario_id, maquina_id, *valores_lectura)
        )
        lectura_id = cursor.lastrowid

        # 3. Registrar diagn?sticos y sus alertas.
        campos_diagnostico = (
            "tipo_anomalia",
            "severidad",
            "variable_afectada",
            "valor_detectado",
            "valor_referencia",
            "unidad",
            "detalle",
            "causa_probable",
            "recomendacion",
            "impacto_estimado_bs"
        )

        for diagnostico in diagnosticos:
            valores = [
                diagnostico.get(campo)
                for campo in campos_diagnostico
            ]

            cursor = db.execute(
                f"""
                INSERT INTO diagnosticos
                (
                    escenario_id,
                    maquina_id,
                    lectura_id,
                    {', '.join(campos_diagnostico)}
                )
                VALUES (?, ?, ?, {', '.join('?' for _ in campos_diagnostico)})
                """,
                (
                    escenario_id,
                    maquina_id,
                    lectura_id,
                    *valores
                )
            )

            diagnostico_id = cursor.lastrowid
            ids_diagnosticos.append(diagnostico_id)

            db.execute(
                "INSERT INTO alertas (diagnostico_id) VALUES (?)",
                (diagnostico_id,)
            )

        # La conexi?n confirma todo al salir correctamente.
        # Si ocurre una excepci?n, conectar() revierte la operaci?n.

    return {
        "escenario_id": escenario_id,
        "lectura_id": lectura_id,
        "diagnosticos_ids": ids_diagnosticos,
        "cantidad_anomalias": len(ids_diagnosticos)
    }


def _validar_valores_lectura(datos):
    campos = ("tension_v", "corriente_a", "corriente_arranque_a", "frecuencia_hz",
              "factor_potencia", "potencia_activa_kw", "potencia_aparente_kva",
              "potencia_reactiva_kvar", "energia_kwh", "produccion_ton")
    for campo in campos:
        valor = datos.get(campo)
        if valor is None:
            continue
        if isinstance(valor, bool):
            raise ValueError(f"{campo} debe ser numérico.")
        try:
            numero = float(valor)
        except (TypeError, ValueError):
            raise ValueError(f"{campo} debe ser numérico.") from None
        if not math.isfinite(numero) or numero < 0:
            raise ValueError(f"{campo} debe ser finito y no negativo.")
        if campo in ("tension_v", "frecuencia_hz") and numero == 0:
            raise ValueError(f"{campo} debe ser mayor que cero.")
        if campo == "factor_potencia" and not 0 < numero <= 1:
            raise ValueError("El factor de potencia debe estar entre 0 y 1.")


def consultar_alertas(estado=None, maquina_id=None, limite=500):
    """Consulta alertas con sus diagn?sticos y datos de m?quina."""

    if isinstance(limite, bool) or not isinstance(limite, int) or limite <= 0:
        raise ValueError("El l?mite debe ser un entero mayor que cero.")

    consulta = """
        SELECT
            a.id AS alerta_id,
            a.estado,
            a.fecha_resolucion,
            a.observacion,
            d.id AS diagnostico_id,
            d.tipo_anomalia,
            d.severidad,
            d.variable_afectada,
            d.valor_detectado,
            d.valor_referencia,
            d.unidad,
            d.detalle,
            d.causa_probable,
            d.recomendacion,
            d.fecha_hora,
            m.id AS maquina_id,
            m.codigo AS maquina_codigo,
            m.nombre AS maquina,
            l.id AS lectura_id,
            l.origen_dato AS origen_dato
        FROM alertas a
        JOIN diagnosticos d ON d.id = a.diagnostico_id
        JOIN maquinas m ON m.id = d.maquina_id
        LEFT JOIN lecturas l ON l.id = d.lectura_id
    """

    condiciones = []
    parametros = []

    if estado is not None:
        estados_validos = ("abierta", "en_revision", "resuelta")
        if estado not in estados_validos:
            raise ValueError("Estado de alerta no v?lido.")
        condiciones.append("a.estado = ?")
        parametros.append(estado)

    if maquina_id is not None:
        if isinstance(maquina_id, bool) or not isinstance(maquina_id, int):
            raise ValueError("El ID de m?quina debe ser entero.")
        condiciones.append("d.maquina_id = ?")
        parametros.append(maquina_id)

    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)

    consulta += " ORDER BY d.fecha_hora DESC, a.id DESC LIMIT ?"
    parametros.append(limite)

    with conectar() as db:
        return [
            dict(fila)
            for fila in db.execute(consulta, parametros).fetchall()
        ]


def actualizar_estado_alerta(alerta_id, estado, observacion=None):
    """Actualiza el estado de una alerta y conserva su observaci?n."""

    if not isinstance(alerta_id, int) and hasattr(alerta_id, "__iter__"):
        return all(actualizar_estado_alerta(int(x), estado, observacion) for x in alerta_id)

    if isinstance(alerta_id, bool) or not isinstance(alerta_id, int):
        raise ValueError("El ID de alerta debe ser entero.")

    estados_validos = ("abierta", "en_revision", "resuelta")
    if estado not in estados_validos:
        raise ValueError("Estado de alerta no v?lido.")

    if observacion is not None and not isinstance(observacion, str):
        raise ValueError("La observaci?n debe ser texto.")

    with conectar() as db:
        if estado == "resuelta":
            cursor = db.execute(
                """
                UPDATE alertas
                SET estado = ?,
                    fecha_resolucion = CURRENT_TIMESTAMP,
                    observacion = ?
                WHERE id = ?
                """,
                (estado, observacion, alerta_id)
            )
        else:
            cursor = db.execute(
                """
                UPDATE alertas
                SET estado = ?,
                    fecha_resolucion = NULL,
                    observacion = ?
                WHERE id = ?
                """,
                (estado, observacion, alerta_id)
            )

        return cursor.rowcount > 0


def consultar_diagnosticos(maquina_id=None, severidad=None, limite=500):
    """Consulta el historial de diagn?sticos con filtros opcionales."""

    if isinstance(limite, bool) or not isinstance(limite, int) or limite <= 0:
        raise ValueError("El l?mite debe ser un entero mayor que cero.")

    consulta = """
        SELECT
            d.*,
            m.codigo AS maquina_codigo,
            m.nombre AS maquina,
            e.nombre AS escenario,
            e.tipo AS tipo_escenario,
            l.fecha_hora AS fecha_lectura,
            l.origen_dato AS origen_dato
        FROM diagnosticos d
        JOIN maquinas m ON m.id = d.maquina_id
        JOIN escenarios e ON e.id = d.escenario_id
        LEFT JOIN lecturas l ON l.id = d.lectura_id
    """

    condiciones = []
    parametros = []

    if maquina_id is not None:
        if isinstance(maquina_id, bool) or not isinstance(maquina_id, int):
            raise ValueError("El ID de m?quina debe ser entero.")
        condiciones.append("d.maquina_id = ?")
        parametros.append(maquina_id)

    if severidad is not None:
        if not isinstance(severidad, str) or not severidad.strip():
            raise ValueError("La severidad debe ser un texto v?lido.")
        condiciones.append("LOWER(d.severidad) = LOWER(?)")
        parametros.append(severidad.strip())

    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)

    consulta += " ORDER BY d.fecha_hora DESC, d.id DESC LIMIT ?"
    parametros.append(limite)

    with conectar() as db:
        return [
            dict(fila)
            for fila in db.execute(consulta, parametros).fetchall()
        ]


def guardar_optimizacion(escenario_id, datos):
    """Guarda una estrategia en el historial."""
    return guardar_optimizaciones(escenario_id, [datos])[0]


def _normalizar_optimizacion(datos):
    if not isinstance(datos, dict):
        raise ValueError("La optimización debe ser un diccionario.")
    estrategia = datos.get("estrategia")
    if not isinstance(estrategia, str) or not estrategia.strip():
        raise ValueError("La estrategia es obligatoria.")

    campos = (
        "demanda_antes_kw",
        "demanda_despues_kw",
        "energia_antes_kwh",
        "energia_despues_kwh",
        "ahorro_estimado_bs"
    )

    valores = []
    for campo in campos:
        valor = datos.get(campo)
        if valor is None:
            valores.append(None)
            continue

        if isinstance(valor, bool):
            raise ValueError(f"{campo} debe ser num?rico.")

        try:
            numero = float(valor)
        except (TypeError, ValueError):
            raise ValueError(f"{campo} debe ser num?rico.")

        import math
        if not math.isfinite(numero):
            raise ValueError(f"{campo} debe ser finito.")
        if numero < 0:
            raise ValueError(f"{campo} no puede ser negativo.")

        valores.append(numero)

    metadatos = json.dumps({k: v for k, v in datos.items() if k not in ("estrategia", *campos)}, ensure_ascii=False, allow_nan=False)
    return estrategia.strip(), valores, metadatos


def guardar_optimizaciones(escenario_id, recomendaciones):
    """Persiste todas las recomendaciones en una sola transacción."""
    if isinstance(escenario_id, bool) or not isinstance(escenario_id, int):
        raise ValueError("El ID de escenario debe ser entero.")
    if not isinstance(recomendaciones, list) or not recomendaciones:
        raise ValueError("Debe proporcionar al menos una recomendación.")
    normalizadas = [_normalizar_optimizacion(x) for x in recomendaciones]
    ids = []
    with conectar() as db:
        for estrategia, valores, metadatos in normalizadas:
            cursor = db.execute(
            """
            INSERT INTO optimizaciones (
                escenario_id,
                estrategia,
                demanda_antes_kw,
                demanda_despues_kw,
                energia_antes_kwh,
                energia_despues_kwh,
                ahorro_estimado_bs,
                metadatos_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (escenario_id, estrategia, *valores, metadatos)
            )
            ids.append(cursor.lastrowid)
    return ids


def consultar_optimizaciones(escenario_id=None, limite=500):
    """Consulta el historial persistente de optimizaciones."""

    if isinstance(limite, bool) or not isinstance(limite, int) or limite <= 0:
        raise ValueError("El l?mite debe ser un entero positivo.")

    if escenario_id is not None:
        if isinstance(escenario_id, bool) or not isinstance(escenario_id, int):
            raise ValueError("El ID de escenario debe ser entero.")

    consulta = """
        SELECT
            o.id,
            o.escenario_id,
            o.estrategia,
            o.demanda_antes_kw,
            o.demanda_despues_kw,
            o.energia_antes_kwh,
            o.energia_despues_kwh,
            o.ahorro_estimado_bs,
            o.metadatos_json,
            o.fecha_hora
        FROM optimizaciones o
    """

    parametros = []

    if escenario_id is not None:
        consulta += " WHERE o.escenario_id = ?"
        parametros.append(escenario_id)

    consulta += " ORDER BY o.fecha_hora DESC, o.id DESC LIMIT ?"
    parametros.append(limite)

    with conectar() as db:
        return [
            dict(fila)
            for fila in db.execute(consulta, parametros).fetchall()
        ]


def registrar_tarifa(datos, conceptos):
    """Registra una tarifa documentada manualmente y sus conceptos."""
    from datetime import date
    if not isinstance(datos, dict) or not isinstance(conceptos, list):
        raise ValueError("La tarifa y sus conceptos tienen formato inválido.")
    requeridos = ("empresa", "distribuidora", "categoria", "nivel_tension", "vigencia_desde", "fuente")
    if any(not isinstance(datos.get(k), str) or not datos[k].strip() for k in requeridos):
        raise ValueError("Empresa, distribuidora, categoría, tensión, vigencia y fuente son obligatorias.")
    try:
        inicio = date.fromisoformat(datos["vigencia_desde"])
        fin = date.fromisoformat(datos["vigencia_hasta"]) if datos.get("vigencia_hasta") else None
    except (TypeError, ValueError):
        raise ValueError("Las fechas de vigencia deben tener formato YYYY-MM-DD.") from None
    if fin and fin < inicio:
        raise ValueError("La fecha final no puede preceder a la inicial.")
    requeridos_concepto = datos.get("conceptos_requeridos", [])
    if not isinstance(requeridos_concepto, list) or any(not isinstance(x, str) or not x.strip() for x in requeridos_concepto):
        raise ValueError("conceptos_requeridos debe ser una lista de códigos.")
    if "verificada" in datos and not isinstance(datos["verificada"], bool):
        raise ValueError("verificada debe ser booleano.")
    fecha_verificacion = datos.get("fecha_verificacion")
    if datos.get("verificada"):
        try:
            fecha_verificacion = date.fromisoformat(fecha_verificacion).isoformat() if fecha_verificacion else date.today().isoformat()
        except (TypeError, ValueError):
            raise ValueError("fecha_verificacion debe usar YYYY-MM-DD.") from None
    for c in conceptos:
        if not isinstance(c, dict) or any(not isinstance(c.get(k), str) or not c[k].strip() for k in ("codigo", "nombre", "tipo", "base_calculo", "unidad")):
            raise ValueError("Cada concepto necesita código, nombre, tipo, base y unidad.")
        if c["tipo"] not in ("energia", "demanda", "fijo", "otro", "impuesto") or c["base_calculo"] not in ("energia_kwh", "demanda_kw", "subtotal", "periodo"):
            raise ValueError("Tipo o base de cálculo de concepto inválidos.")
        valor = c.get("valor")
        if isinstance(valor, bool):
            raise ValueError("El valor del concepto debe ser numérico.")
        try:
            valor = float(valor)
        except (TypeError, ValueError):
            raise ValueError("El valor del concepto debe ser numérico.") from None
        if not math.isfinite(valor) or valor < 0:
            raise ValueError("El valor del concepto debe ser finito y no negativo.")
        if "incluido" in c and not isinstance(c["incluido"], bool):
            raise ValueError("incluido debe ser booleano.")
    with conectar() as db:
        cur = db.execute("""INSERT INTO tarifas(empresa,distribuidora,categoria,nivel_tension,vigencia_desde,vigencia_hasta,fuente,resolucion,verificada,fecha_verificacion,conceptos_requeridos)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (datos["empresa"].strip(), datos["distribuidora"].strip(), datos["categoria"].strip(), datos["nivel_tension"].strip(), inicio.isoformat(), fin.isoformat() if fin else None, datos["fuente"].strip(), datos.get("resolucion"), int(bool(datos.get("verificada", False))), fecha_verificacion, json.dumps(requeridos_concepto, ensure_ascii=False)))
        tarifa_id = cur.lastrowid
        for c in conceptos:
            db.execute("""INSERT INTO conceptos_tarifa(tarifa_id,codigo,nombre,tipo,base_calculo,valor,unidad,incluido)
                VALUES(?,?,?,?,?,?,?,?)""", (tarifa_id,c["codigo"].strip(),c["nombre"].strip(),c["tipo"],c["base_calculo"],float(c["valor"]),c["unidad"].strip(),int(bool(c.get("incluido", True)))))
        return tarifa_id


def consultar_tarifas(empresa=None, distribuidora=None, categoria=None, nivel_tension=None, fecha=None, incluir_vencidas=False):
    from datetime import date
    fecha = date.today().isoformat() if fecha is None else date.fromisoformat(fecha).isoformat()
    condiciones, valores = ["activa=1"], []
    for campo, valor in (("empresa", empresa), ("distribuidora", distribuidora), ("categoria", categoria), ("nivel_tension", nivel_tension)):
        if valor is not None:
            condiciones.append(f"{campo}=?")
            valores.append(valor)
    if not incluir_vencidas:
        condiciones.extend(["vigencia_desde<=?", "(vigencia_hasta IS NULL OR vigencia_hasta>=?)"])
        valores.extend([fecha, fecha])
    with conectar() as db:
        rows = db.execute("SELECT * FROM tarifas WHERE " + " AND ".join(condiciones) + " ORDER BY vigencia_desde DESC,id DESC", valores).fetchall()
        resultados = []
        for row in rows:
            tarifa = dict(row)
            tarifa["conceptos_requeridos"] = json.loads(tarifa["conceptos_requeridos"])
            tarifa["conceptos"] = [dict(x) for x in db.execute("SELECT codigo,nombre,tipo,base_calculo,valor,unidad,incluido FROM conceptos_tarifa WHERE tarifa_id=? ORDER BY id", (row["id"],))]
            resultados.append(tarifa)
        return resultados


def consultar_tarifa(tarifa_id):
    if isinstance(tarifa_id, bool) or not isinstance(tarifa_id, int):
        raise ValueError("El ID de tarifa debe ser entero.")
    with conectar() as db:
        row = db.execute("SELECT * FROM tarifas WHERE id=?", (tarifa_id,)).fetchone()
        if row is None:
            return None
        tarifa = dict(row)
        tarifa["conceptos_requeridos"] = json.loads(tarifa["conceptos_requeridos"])
        tarifa["conceptos"] = [dict(x) for x in db.execute("SELECT codigo,nombre,tipo,base_calculo,valor,unidad,incluido FROM conceptos_tarifa WHERE tarifa_id=? ORDER BY id", (tarifa_id,))]
        return tarifa


def guardar_historial_economico(tarifa_id, parametros, resultado):
    with conectar() as db:
        cur = db.execute("INSERT INTO historial_economico(tarifa_id,parametros_json,resultado_json,estado) VALUES(?,?,?,?)", (tarifa_id, json.dumps(parametros, ensure_ascii=False, allow_nan=False), json.dumps(resultado, ensure_ascii=False, allow_nan=False), resultado["estado"]))
        return cur.lastrowid


def consultar_historial_economico(limite=500):
    if isinstance(limite, bool) or not isinstance(limite, int) or limite <= 0:
        raise ValueError("El límite debe ser entero positivo.")
    with conectar() as db:
        filas = db.execute("SELECT * FROM historial_economico ORDER BY fecha_calculo DESC,id DESC LIMIT ?", (limite,)).fetchall()
        return [{**dict(f), "parametros": json.loads(f["parametros_json"]), "resultado": json.loads(f["resultado_json"])} for f in filas]


# Adaptadores de persistencia del frontend anterior. Mantienen los registros
# dentro del mismo esquema y marcan todas sus lecturas como simuladas.
def crear_escenario(escalonado, fallas, inicio):
    with conectar() as con:
        cursor = con.execute("INSERT INTO escenarios(nombre,tipo,origen,descripcion,fecha_inicio) VALUES(?,?,'simulador',?,?)",
            ("Arranque escalonado" if escalonado else "Arranque simultáneo", "arranque",
             json.dumps(fallas, ensure_ascii=False), inicio.isoformat(sep=" ")))
        return cursor.lastrowid


def guardar_escenario_simulado(escalonado, fallas, lecturas, hallazgos, inicio):
    """Guarda escenario, serie de lecturas, diagnósticos y alertas atómicamente."""
    from datetime import datetime, timedelta
    if hasattr(lecturas, "to_dict"):
        filas = lecturas.to_dict("records")
    elif isinstance(lecturas, list):
        filas = lecturas
    else:
        raise ValueError("Las lecturas deben ser una lista o una tabla con to_dict.")
    if not isinstance(fallas, dict) or not isinstance(hallazgos, list):
        raise ValueError("Fallas y hallazgos deben ser estructuras válidas.")
    if not isinstance(inicio, datetime):
        raise ValueError("La fecha inicial debe ser datetime.")

    with conectar() as con:
        cur = con.execute(
            "INSERT INTO escenarios(nombre,tipo,origen,descripcion,fecha_inicio) VALUES(?,?,'simulador',?,?)",
            ("Arranque escalonado" if escalonado else "Arranque simultáneo", "arranque",
             json.dumps(fallas, ensure_ascii=False, allow_nan=False), inicio.isoformat(sep=" ")),
        )
        escenario_id = cur.lastrowid
        ultima_lectura = {}
        for fila in filas:
            if not isinstance(fila, dict):
                raise ValueError("Cada lectura debe ser un diccionario.")
            codigo = str(fila.get("maquina", ""))
            maquina = con.execute("SELECT id FROM maquinas WHERE codigo=? AND activa=1", (codigo,)).fetchone()
            if maquina is None:
                raise ValueError(f"No existe una máquina activa con código {codigo}.")
            valores = {
                "tension_v": fila.get("tension_v"), "corriente_a": fila.get("corriente_a"),
                "frecuencia_hz": fila.get("frecuencia_hz"), "factor_potencia": fila.get("cos_phi"),
                "potencia_activa_kw": fila.get("potencia_kw"), "potencia_aparente_kva": fila.get("potencia_kva"),
                "potencia_reactiva_kvar": fila.get("potencia_kvar"),
                "energia_kwh": fila.get("energia_kwh", float(fila.get("potencia_kw") or 0) / 3600),
            }
            _validar_valores_lectura(valores)
            segundos = float(fila.get("t", 0))
            if not math.isfinite(segundos) or segundos < 0:
                raise ValueError("El tiempo de la lectura debe ser finito y no negativo.")
            instante = inicio + timedelta(seconds=segundos)
            cur = con.execute("""INSERT INTO lecturas(escenario_id,maquina_id,fecha_hora,origen_dato,
                tension_v,corriente_a,frecuencia_hz,factor_potencia,potencia_activa_kw,potencia_aparente_kva,
                potencia_reactiva_kvar,energia_kwh) VALUES(?,?,?,'simulado',?,?,?,?,?,?,?,?)""",
                (escenario_id, maquina["id"], instante.isoformat(sep=" "), valores["tension_v"],
                 valores["corriente_a"], valores["frecuencia_hz"], valores["factor_potencia"],
                 valores["potencia_activa_kw"], valores["potencia_aparente_kva"],
                 valores["potencia_reactiva_kvar"], valores["energia_kwh"]))
            ultima_lectura[codigo] = cur.lastrowid

        for hallazgo in hallazgos:
            codigo = str(hallazgo.get("maquina", "")).split(" ", 1)[0]
            maquina = con.execute("SELECT id FROM maquinas WHERE codigo=? AND activa=1", (codigo,)).fetchone()
            if maquina is None:
                raise ValueError(f"El hallazgo refiere a una máquina desconocida o inactiva: {codigo}.")
            campos = ("tipo_anomalia", "severidad", "variable_afectada", "valor_detectado",
                      "valor_referencia", "unidad", "detalle", "causa_probable", "recomendacion")
            valores = [hallazgo.get(k) for k in campos]
            if not valores[0] or not valores[1] or not valores[-1]:
                raise ValueError("El diagnóstico necesita anomalía, severidad y recomendación.")
            cur = con.execute(f"""INSERT INTO diagnosticos(escenario_id,maquina_id,lectura_id,{','.join(campos)})
                VALUES(?,?,?,{','.join('?' for _ in campos)})""",
                (escenario_id, maquina["id"], ultima_lectura.get(codigo), *valores))
            con.execute("INSERT INTO alertas(diagnostico_id) VALUES(?)", (cur.lastrowid,))
        return escenario_id


def guardar_lecturas(lecturas, escenario_id, inicio):
    import pandas as pd
    if not isinstance(lecturas, pd.DataFrame):
        raise ValueError("Las lecturas deben ser una tabla de pandas.")
    filas = lecturas.to_dict("records")
    ultimas = {}
    with conectar() as db:
        for fila in filas:
            codigo = str(fila["maquina"])
            maquina = db.execute("SELECT id FROM maquinas WHERE codigo=?", (codigo,)).fetchone()
            if maquina is None:
                raise ValueError(f"No existe la máquina {codigo} en el catálogo.")
            fecha = inicio + __import__("datetime").timedelta(seconds=float(fila.get("t", 0)))
            cursor = db.execute("""INSERT INTO lecturas(escenario_id,maquina_id,fecha_hora,origen_dato,tension_v,corriente_a,frecuencia_hz,factor_potencia,potencia_activa_kw,potencia_aparente_kva,potencia_reactiva_kvar,energia_kwh)
                VALUES(?,?,?,'simulado',?,?,?,?,?,?,?,?)""",
                (escenario_id, maquina["id"], fecha.isoformat(sep=" "), fila.get("tension_v"), fila.get("corriente_a"), fila.get("frecuencia_hz"), fila.get("cos_phi"), fila.get("potencia_kw"), fila.get("potencia_kva"), fila.get("potencia_kvar"), fila.get("potencia_kw", 0)/3600))
            ultimas[codigo] = cursor.lastrowid
    return ultimas


def guardar_alertas(hallazgos, escenario_id, inicio):
    with conectar() as con:
        for h in hallazgos:
            codigo = str(h.get("maquina", "")).split(" ", 1)[0]
            maquina = con.execute("SELECT id FROM maquinas WHERE codigo=?", (codigo,)).fetchone()
            if maquina is None:
                continue
            lectura = con.execute("SELECT id FROM lecturas WHERE escenario_id=? AND maquina_id=? ORDER BY fecha_hora DESC,id DESC LIMIT 1", (escenario_id, maquina["id"])).fetchone()
            cursor = con.execute("""INSERT INTO diagnosticos(escenario_id,maquina_id,lectura_id,tipo_anomalia,severidad,variable_afectada,valor_detectado,valor_referencia,unidad,detalle,causa_probable,recomendacion,fecha_hora)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""", (escenario_id,maquina["id"],lectura["id"] if lectura else None,h.get("problema","Hallazgo"),h.get("severidad","Media"),h.get("variable"),h.get("valor_detectado"),h.get("valor_referencia"),h.get("unidad"),h.get("detalle"),h.get("causa"),h.get("recomendacion",h.get("propuesta")),inicio.isoformat(sep=" ")))
            con.execute("INSERT INTO alertas(diagnostico_id) VALUES(?)", (cursor.lastrowid,))


def leer_historial(escenario_id=None):
    import pandas as pd
    with conectar() as con:
        where, params = (" WHERE e.id=?", (escenario_id,)) if escenario_id is not None else ("", ())
        escenarios = pd.read_sql_query("SELECT e.id,e.fecha_inicio AS fecha_hora,e.nombre,e.tipo AS arranque,(SELECT COUNT(*) FROM diagnosticos d WHERE d.escenario_id=e.id) AS alertas,e.origen FROM escenarios e"+where+" ORDER BY e.fecha_inicio DESC", con, params=params)
        alertas = pd.read_sql_query("SELECT a.id,d.fecha_hora,e.nombre AS escenario_nombre,m.codigo||' '||m.nombre AS maquina,d.tipo_anomalia AS problema,d.causa_probable AS causa,d.recomendacion,d.severidad,a.estado FROM alertas a JOIN diagnosticos d ON d.id=a.diagnostico_id JOIN escenarios e ON e.id=d.escenario_id JOIN maquinas m ON m.id=d.maquina_id"+where.replace("e.id", "e.id")+" ORDER BY d.fecha_hora DESC", con, params=params)
        lecturas = pd.read_sql_query("SELECT l.fecha_hora,l.corriente_a,l.potencia_activa_kw AS potencia_kw,l.potencia_reactiva_kvar AS potencia_kvar,l.tension_v,l.factor_potencia AS cos_phi,l.maquina_id AS maquina FROM lecturas l JOIN escenarios e ON e.id=l.escenario_id"+where+" ORDER BY l.fecha_hora", con, params=params)
        return {"escenarios": escenarios, "alertas": alertas, "lecturas": lecturas}
