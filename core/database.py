import sqlite3
from pathlib import Path
from contextlib import contextmanager

RUTA_PROYECTO = Path(__file__).resolve().parent.parent
RUTA_BD = RUTA_PROYECTO / "data" / "picoff.db"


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


def iniciar_bd():
    with conectar() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS maquinas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT NOT NULL UNIQUE,
            nombre TEXT NOT NULL,
            area TEXT NOT NULL,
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
            "factor_arranque_max"
        )

        for campo in nuevas_columnas:
            if campo not in columnas:
                db.execute(
                    f"ALTER TABLE maquinas ADD COLUMN {campo} REAL"
                )


def registrar_maquina(datos):
    campos = (
        "codigo", "nombre", "area", "funcion", "potencia_kw",
        "tension_nominal_v", "fases", "frecuencia_nominal_hz",
        "corriente_nominal_a", "factor_potencia", "eficiencia_pct",
        "tipo_arranque", "horario_inicio", "horario_fin",
        "produccion_kg_h", "potencia_entrada_kw",
        "factor_arranque_min", "factor_arranque_max"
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

    valores = [datos.get(campo) for campo in campos]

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
    campos_permitidos = (
        "codigo", "nombre", "area", "funcion", "potencia_kw",
        "tension_nominal_v", "fases", "frecuencia_nominal_hz",
        "corriente_nominal_a", "factor_potencia", "eficiencia_pct",
        "tipo_arranque", "horario_inicio", "horario_fin",
        "produccion_kg_h", "potencia_entrada_kw",
        "factor_arranque_min", "factor_arranque_max"
    )

    cambios = {
        campo: datos[campo]
        for campo in campos_permitidos
        if campo in datos
    }

    if not cambios:
        raise ValueError("No se proporcionaron campos para actualizar.")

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
        return [dict(fila) for fila in db.execute(consulta).fetchall()]


def desactivar_maquina(maquina_id):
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
    campos = (
        "tipo_anomalia", "severidad", "variable_afectada",
        "valor_detectado", "valor_referencia", "causa_probable",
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

    origen = lectura.get("origen_dato", "simulado")

    if origen not in ("simulado", "real"):
        raise ValueError("El origen debe ser 'simulado' o 'real'.")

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
            d.causa_probable,
            d.recomendacion,
            d.fecha_hora,
            m.id AS maquina_id,
            m.codigo AS maquina_codigo,
            m.nombre AS maquina,
            l.id AS lectura_id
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
            l.fecha_hora AS fecha_lectura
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
    """Guarda una estrategia de optimizaci?n en el historial."""

    if isinstance(escenario_id, bool) or not isinstance(escenario_id, int):
        raise ValueError("El ID de escenario debe ser entero.")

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

        valores.append(numero)

    with conectar() as db:
        cursor = db.execute(
            """
            INSERT INTO optimizaciones (
                escenario_id,
                estrategia,
                demanda_antes_kw,
                demanda_despues_kw,
                energia_antes_kwh,
                energia_despues_kwh,
                ahorro_estimado_bs
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (escenario_id, estrategia.strip(), *valores)
        )

        return cursor.lastrowid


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
