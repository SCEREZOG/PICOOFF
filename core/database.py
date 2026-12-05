"""Base de datos SQLite de PICOFF: guarda máquinas, escenarios, lecturas y alertas
para tener historial entre sesiones.

El archivo picooff.db se crea en la raíz del proyecto y está en .gitignore:
cada computadora tiene su propio historial.
"""
import math
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

RUTA_BD = Path(__file__).resolve().parent.parent / "picooff.db"
RAIZ3 = math.sqrt(3)
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"

# Ficha técnica: mismas columnas que data/maquinas.csv (sin id ni nombre).
# Si se agrega una columna aquí, iniciar_bd() la añade sola a una base ya existente.
COLUMNAS_MAQUINAS = {
    "funcion": "TEXT",
    "area": "TEXT",
    "potencia_kw": "REAL",
    "tension_v": "REAL",
    "fases": "INTEGER",
    "frecuencia_hz": "REAL",
    "corriente_nominal_a": "REAL",       # vacío = se calcula
    "cos_phi": "REAL",
    "eficiencia_pct": "REAL",
    "factor_arranque": "REAL",
    "tipo_arranque": "TEXT",
    "horario_inicio": "TEXT",
    "horario_fin": "TEXT",
    "horas_dia": "REAL",
    "produccion_kg_h": "REAL",
}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS maquinas (
    id     TEXT PRIMARY KEY,
    nombre TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS escenarios (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_hora             TEXT NOT NULL,
    nombre                 TEXT NOT NULL,
    arranque               TEXT NOT NULL CHECK (arranque IN ('simultaneo', 'escalonado')),
    maquina_vacio          TEXT REFERENCES maquinas(id),
    maquina_sobrecorriente TEXT REFERENCES maquinas(id),
    caida_tension          INTEGER NOT NULL DEFAULT 0,
    origen                 TEXT NOT NULL DEFAULT 'simulado'
);

CREATE TABLE IF NOT EXISTS lecturas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_hora    TEXT NOT NULL,
    maquina       TEXT NOT NULL REFERENCES maquinas(id),
    tension_v     REAL,
    corriente_a   REAL,
    potencia_kw   REAL,
    potencia_kva  REAL,
    potencia_kvar REAL,
    cos_phi       REAL,
    frecuencia_hz REAL,
    escenario     INTEGER NOT NULL REFERENCES escenarios(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS alertas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_hora    TEXT NOT NULL,
    maquina       TEXT NOT NULL,          -- "M3 Ventilador..." o "Planta"
    problema      TEXT NOT NULL,
    detalle       TEXT,
    causa         TEXT,
    recomendacion TEXT,
    severidad     TEXT NOT NULL CHECK (severidad IN ('Alta', 'Media', 'Baja')),
    estado        TEXT NOT NULL DEFAULT 'abierta' CHECK (estado IN ('abierta', 'resuelta')),
    escenario     INTEGER REFERENCES escenarios(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_lecturas_escenario ON lecturas(escenario);
CREATE INDEX IF NOT EXISTS idx_alertas_escenario ON alertas(escenario);
"""


def _conectar(ruta=RUTA_BD):
    """Abre la base y activa las claves foráneas (SQLite las trae apagadas)."""
    con = sqlite3.connect(ruta)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def iniciar_bd(maquinas=None, ruta=RUTA_BD):
    """Crea las tablas si no existen y agrega a `maquinas` las columnas de la ficha
    técnica que falten (migración: no se pierde el historial). Si se pasa el
    DataFrame de máquinas (data/maquinas.csv), las inserta o actualiza."""
    with closing(_conectar(ruta)) as con, con:
        con.executescript(ESQUEMA)
        existentes = {fila[1] for fila in con.execute("PRAGMA table_info(maquinas)")}
        for columna, tipo in COLUMNAS_MAQUINAS.items():
            if columna not in existentes:
                con.execute(f"ALTER TABLE maquinas ADD COLUMN {columna} {tipo}")
        if maquinas is not None:
            columnas = ["id", "nombre"] + [c for c in COLUMNAS_MAQUINAS if c in maquinas.columns]
            datos = maquinas[columnas].astype(object).where(maquinas[columnas].notna(), None)
            actualizar = ", ".join(f"{c} = excluded.{c}" for c in columnas[1:])
            con.executemany(
                f"""INSERT INTO maquinas ({', '.join(columnas)})
                    VALUES ({', '.join('?' * len(columnas))})
                    ON CONFLICT(id) DO UPDATE SET {actualizar}""",
                datos.itertuples(index=False, name=None),
            )


def crear_escenario(escalonado, fallas=None, inicio=None, ruta=RUTA_BD):
    """Registra una corrida de la simulación y devuelve su id.
    fallas: el mismo diccionario que recibe simular_arranque()."""
    fallas = fallas or {}
    inicio = inicio or datetime.now()
    arranque = "escalonado" if escalonado else "simultaneo"
    partes = ["Escalonado" if escalonado else "Simultáneo"]
    if fallas.get("vacio"):
        partes.append(f"vacío {fallas['vacio']}")
    if fallas.get("sobrecorriente"):
        partes.append(f"sobrecorriente {fallas['sobrecorriente']}")
    if fallas.get("caida_tension"):
        partes.append("caída de tensión")
    with closing(_conectar(ruta)) as con, con:
        cur = con.execute(
            """INSERT INTO escenarios (fecha_hora, nombre, arranque, maquina_vacio,
                                       maquina_sobrecorriente, caida_tension)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (inicio.strftime(FORMATO_FECHA), " · ".join(partes), arranque,
             fallas.get("vacio") or None, fallas.get("sobrecorriente") or None,
             int(bool(fallas.get("caida_tension")))),
        )
        return cur.lastrowid


def guardar_lecturas(lecturas, escenario_id, inicio=None, ruta=RUTA_BD):
    """Guarda el DataFrame de simular_arranque(). La columna t (segundos) se
    convierte en fecha_hora = inicio + t. Usa kVA y kVAr del simulador (que ya
    considera las fases); si no vienen (por ejemplo, de un medidor que solo da
    V, A, kW), los calcula suponiendo trifásico:
        S = √3 · V · I        Q = √(S² − P²)
    Devuelve cuántas filas guardó."""
    inicio = inicio or datetime.now()
    df = lecturas.copy()
    df["fecha_hora"] = [(inicio + timedelta(seconds=int(t))).strftime(FORMATO_FECHA)
                        for t in df["t"]]
    if "potencia_kva" not in df:
        df["potencia_kva"] = (RAIZ3 * df["tension_v"] * df["corriente_a"] / 1000).round(2)
    if "potencia_kvar" not in df:
        df["potencia_kvar"] = np.sqrt(
            (df["potencia_kva"] ** 2 - df["potencia_kw"] ** 2).clip(lower=0)).round(2)
    df["escenario"] = escenario_id
    columnas = ["fecha_hora", "maquina", "tension_v", "corriente_a", "potencia_kw",
                "potencia_kva", "potencia_kvar", "cos_phi", "frecuencia_hz", "escenario"]
    with closing(_conectar(ruta)) as con, con:
        con.executemany(
            f"INSERT INTO lecturas ({', '.join(columnas)}) VALUES ({', '.join('?' * len(columnas))})",
            df[columnas].itertuples(index=False, name=None),
        )
    return len(df)


def guardar_alertas(hallazgos, escenario_id=None, fecha_hora=None, ruta=RUTA_BD):
    """Guarda la lista que devuelve diagnosticar(). Cada alerta entra como 'abierta'.
    Devuelve cuántas alertas guardó."""
    fecha = (fecha_hora or datetime.now()).strftime(FORMATO_FECHA)
    filas = [(fecha, h["maquina"], h["problema"], h.get("detalle"), h.get("causa"),
              h.get("propuesta"), h["severidad"], escenario_id) for h in hallazgos]
    with closing(_conectar(ruta)) as con, con:
        con.executemany(
            """INSERT INTO alertas (fecha_hora, maquina, problema, detalle, causa,
                                    recomendacion, severidad, escenario)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            filas,
        )
    return len(filas)


def actualizar_estado_alerta(ids, estado, ruta=RUTA_BD):
    """Cambia el estado ('abierta' o 'resuelta') de una o varias alertas.
    Devuelve cuántas cambió."""
    if estado not in ("abierta", "resuelta"):
        raise ValueError("estado debe ser 'abierta' o 'resuelta'")
    ids = [int(i) for i in ids]
    if not ids:
        return 0
    with closing(_conectar(ruta)) as con, con:
        cur = con.execute(
            f"UPDATE alertas SET estado = ? WHERE id IN ({', '.join('?' * len(ids))})",
            [estado, *ids])
        return cur.rowcount


def leer_historial(escenario_id=None, ruta=RUTA_BD):
    """Devuelve un diccionario de DataFrames: escenarios, alertas y lecturas.
    Sin escenario_id: todos los escenarios y alertas (lo más reciente primero) y
    lecturas vacío, para no cargar miles de filas sin necesidad.
    Con escenario_id: ese escenario, sus alertas y sus lecturas."""
    filtro, params = ("WHERE e.id = ?", (escenario_id,)) if escenario_id else ("", ())
    with closing(_conectar(ruta)) as con:
        escenarios = pd.read_sql_query(
            f"""SELECT e.*,
                       (SELECT COUNT(*) FROM alertas a WHERE a.escenario = e.id) AS alertas
                FROM escenarios e {filtro} ORDER BY e.id DESC""", con, params=params)
        alertas = pd.read_sql_query(
            f"""SELECT a.id, a.fecha_hora, a.maquina, a.problema, a.detalle, a.causa,
                       a.recomendacion, a.severidad, a.estado, a.escenario,
                       e.nombre AS escenario_nombre
                FROM alertas a LEFT JOIN escenarios e ON e.id = a.escenario
                {filtro} ORDER BY a.id DESC""", con, params=params)
        if escenario_id:
            lecturas = pd.read_sql_query(
                "SELECT * FROM lecturas WHERE escenario = ? ORDER BY fecha_hora, maquina",
                con, params=(escenario_id,))
        else:
            lecturas = pd.DataFrame()
    return {"escenarios": escenarios, "alertas": alertas, "lecturas": lecturas}
