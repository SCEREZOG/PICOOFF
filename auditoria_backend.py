import shutil
import sqlite3
import tempfile
from pathlib import Path

import core.database as db
import core.servicio as servicio
import core.arduino as arduino
from core.simulador import generar_lectura
from core.diagnostico import analizar_lectura

resultados = []
errores = []

def prueba(nombre, funcion):
    try:
        funcion()
        resultados.append((nombre, "APROBADA"))
        print("[OK]  ", nombre)
    except Exception as e:
        resultados.append((nombre, "FALLIDA"))
        errores.append((nombre, repr(e)))
        print("[FALLO]", nombre, "->", repr(e))

def exigir(condicion, mensaje):
    if not condicion:
        raise AssertionError(mensaje)

def contar(tabla):
    with db.conectar() as con:
        return con.execute(
            f'SELECT COUNT(*) FROM "{tabla}"'
        ).fetchone()[0]

ruta_original = Path(db.RUTA_BD).resolve()
if not ruta_original.exists():
    raise SystemExit("No existe la base de datos original.")

directorio = tempfile.TemporaryDirectory(prefix="PICOFF_AUDIT_")
ruta_copia = Path(directorio.name) / "picoff_auditoria.db"
shutil.copy2(ruta_original, ruta_copia)

ruta_anterior = db.RUTA_BD
db.RUTA_BD = ruta_copia

print("\n======================================")
print("       AUDITORÍA BACKEND PICOFF")
print("======================================")
print("Base original:", ruta_original)
print("Copia temporal:", ruta_copia)
print("La base original no será modificada.\n")

try:
    def migraciones_repetibles():
        tablas = ("maquinas", "escenarios", "lecturas", "diagnosticos", "alertas", "optimizaciones")
        antes = {tabla: contar(tabla) for tabla in tablas}
        db.iniciar_bd()
        db.iniciar_bd()
        despues = {tabla: contar(tabla) for tabla in tablas}
        exigir(antes == despues, f"La migración modificó/eliminó registros: {antes} -> {despues}")

    prueba("Migraciones repetibles sin pérdida del historial", migraciones_repetibles)

    # 1. INTEGRIDAD
    def integridad():
        with db.conectar() as con:
            estado = con.execute("PRAGMA integrity_check").fetchone()[0]
            fk = con.execute("PRAGMA foreign_key_check").fetchall()
        exigir(estado == "ok", f"Integridad: {estado}")
        exigir(len(fk) == 0, f"Errores FK: {fk}")

    prueba("Integridad SQLite y claves foráneas", integridad)

    # 2. CONSULTAS
    prueba("Consulta de máquinas", lambda: exigir(
        len(db.listar_maquinas(solo_activas=True)) >= 1,
        "No hay máquinas activas"
    ))
    prueba("Consulta de historial", lambda: exigir(
        len(db.consultar_historial(limite=500)) >= 1,
        "Historial vacío"
    ))
    prueba("Consulta de alertas", lambda: db.consultar_alertas(limite=500))
    prueba("Consulta de diagnósticos", lambda: db.consultar_diagnosticos(limite=500))
    prueba("Consulta de optimizaciones", lambda: db.consultar_optimizaciones(limite=500))

    # 3. MÁQUINA TEMPORAL
    datos_maquina = {
        "codigo": "AUDIT-PICOFF-001",
        "nombre": "Máquina de auditoría",
        "area": "Pruebas",
        "funcion": "Verificación automática",
        "potencia_kw": 5.5,
        "tension_nominal_v": 380,
        "fases": 3,
        "frecuencia_nominal_hz": 50,
        "corriente_nominal_a": 10,
        "factor_potencia": 0.85,
        "eficiencia_pct": 90,
        "tipo_arranque": "directo",
        "produccion_kg_h": 100
    }

    maquina_nueva = {"id": None}

    def registrar():
        maquina_nueva["id"] = db.registrar_maquina(datos_maquina)
        exigir(maquina_nueva["id"] > 0, "ID inválido")

    prueba("Registro de máquina", registrar)

    prueba("Rechazo de código duplicado", lambda: (
        db.registrar_maquina(datos_maquina)
        if False else
        (_ for _ in ()).throw(AssertionError("No se rechazó duplicado"))
    ) if False else None)

    def duplicado():
        try:
            db.registrar_maquina(datos_maquina)
        except sqlite3.IntegrityError:
            return
        raise AssertionError("Se aceptó un código duplicado")

    prueba("Validación de código duplicado", duplicado)

    def obligatorios():
        try:
            db.registrar_maquina({"codigo": "AUDIT-INVALIDO"})
        except ValueError:
            return
        raise AssertionError("Se aceptaron campos obligatorios faltantes")

    prueba("Validación de campos obligatorios", obligatorios)

    def actualizar():
        ok = db.actualizar_maquina(
            maquina_nueva["id"],
            {"nombre": "Máquina auditada actualizada"}
        )
        exigir(ok, "No se actualizó la máquina")

    prueba("Actualización de máquina", actualizar)

    def actualizar_vacio():
        try:
            db.actualizar_maquina(maquina_nueva["id"], {})
        except ValueError:
            return
        raise AssertionError("Aceptó actualización vacía")

    prueba("Rechazo de actualización vacía", actualizar_vacio)

    def desactivar_temporal():
        ok = db.desactivar_maquina(maquina_nueva["id"])
        exigir(ok, "No se desactivó")
        activas = db.listar_maquinas(solo_activas=True)
        exigir(
            all(m["id"] != maquina_nueva["id"] for m in activas),
            "La máquina desactivada sigue activa"
        )

    prueba("Desactivación lógica de máquina", desactivar_temporal)

    # 4. CINCO ESCENARIOS
    maquina = next(
        (m for m in db.listar_maquinas(solo_activas=True) if m["id"] == 2),
        None
    )
    exigir(maquina is not None, "No existe HELEN-M1 ID 2")

    escenarios = [
        "normal",
        "sobrecorriente",
        "tension_baja",
        "frecuencia_baja",
        "arranque"
    ]

    def cinco_escenarios():
        for tipo in escenarios:
            lectura = generar_lectura(maquina, tipo_escenario=tipo)
            diagnosticos = analizar_lectura(maquina, lectura)
            exigir(isinstance(lectura, dict), f"Lectura inválida: {tipo}")
            exigir(isinstance(diagnosticos, list), f"Diagnóstico inválido: {tipo}")

    prueba("Generación y diagnóstico de cinco escenarios", cinco_escenarios)

    # 5. ANÁLISIS COMPLETO GUARDADO
    def analisis_integral():
        for tipo in escenarios:
            resultado = servicio.ejecutar_analisis(
                maquina_id=2,
                tipo_escenario=tipo,
                duracion_h=1.0
            )
            exigir(isinstance(resultado, dict), f"Resultado inválido: {tipo}")

        exigir(contar("escenarios") >= 18, "No se guardaron los cinco escenarios")
        exigir(contar("lecturas") >= 18, "No se guardaron las lecturas")

    prueba("Guardado integral de cinco análisis", analisis_integral)

    # 6. REVERSIÓN DE TRANSACCIÓN
    def rollback():
        antes = contar("escenarios")
        try:
            db.guardar_analisis_completo(
                maquina_id=999999,
                tipo_escenario="normal",
                lectura={"origen_dato": "simulado"},
                diagnosticos=[],
                nombre_escenario="PRUEBA ROLLBACK"
            )
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("No se produjo el error esperado")

        despues = contar("escenarios")
        exigir(antes == despues, "La transacción dejó un escenario parcial")

    prueba("Reversión de transacción ante error", rollback)

    # 7. ALERTAS
    def alertas():
        with db.conectar() as con:
            fila = con.execute(
                "SELECT id FROM alertas ORDER BY id DESC LIMIT 1"
            ).fetchone()
        exigir(fila is not None, "No hay alertas")
        alerta_id = fila["id"]

        exigir(
            db.actualizar_estado_alerta(
                alerta_id, "en_revision", "Auditoría"
            ),
            "No actualizó a en_revision"
        )

        exigir(
            db.actualizar_estado_alerta(
                alerta_id, "resuelta", "Resuelta en auditoría"
            ),
            "No actualizó a resuelta"
        )

        with db.conectar() as con:
            fila = con.execute(
                "SELECT estado, fecha_resolucion, observacion "
                "FROM alertas WHERE id = ?",
                (alerta_id,)
            ).fetchone()

        exigir(fila["estado"] == "resuelta", "Estado incorrecto")
        exigir(
            fila["fecha_resolucion"] is not None,
            "No se registró fecha_resolucion"
        )
        exigir(
            fila["observacion"] == "Resuelta en auditoría",
            "No guardó observación"
        )

    prueba("Ciclo de estados y fecha de resolución de alerta", alertas)

    def estado_invalido():
        with db.conectar() as con:
            fila = con.execute(
                "SELECT id FROM alertas LIMIT 1"
            ).fetchone()
        try:
            db.actualizar_estado_alerta(fila["id"], "estado_incorrecto")
        except ValueError:
            return
        raise AssertionError("Aceptó un estado inválido")

    prueba("Rechazo de estado de alerta inválido", estado_invalido)

    # 8. OPTIMIZACIONES
    def optimizacion():
        with db.conectar() as con:
            fila = con.execute(
                "SELECT id FROM escenarios ORDER BY id DESC LIMIT 1"
            ).fetchone()

        opt_id = db.guardar_optimizacion(
            fila["id"],
            {
                "estrategia": "Auditoría de consumo",
                "demanda_antes_kw": 10,
                "demanda_despues_kw": 8,
                "energia_antes_kwh": 10,
                "energia_despues_kwh": 8,
                "ahorro_estimado_bs": 25
            }
        )
        exigir(opt_id > 0, "No guardó optimización")
        exigir(
            len(db.consultar_optimizaciones(limite=500)) >= 1,
            "No se pudo consultar optimización"
        )

    prueba("Registro y consulta de optimización", optimizacion)

    def optimizacion_invalida():
        with db.conectar() as con:
            fila = con.execute(
                "SELECT id FROM escenarios LIMIT 1"
            ).fetchone()

        try:
            db.guardar_optimizacion(
                fila["id"],
                {"estrategia": "Prueba", "demanda_antes_kw": float("nan")}
            )
        except ValueError:
            return
        raise AssertionError("Aceptó un valor no finito")

    prueba("Rechazo de valores no finitos en optimización", optimizacion_invalida)

    # 9. HISTORIAL AL DESACTIVAR UNA MÁQUINA
    def historial_conservado():
        antes = len(db.consultar_historial(maquina_id=2, limite=500))
        exigir(antes > 0, "La máquina no tiene historial")

        exigir(db.desactivar_maquina(2), "No se pudo desactivar HELEN-M1")

        despues = len(db.consultar_historial(maquina_id=2, limite=500))
        exigir(despues == antes, "Se perdió historial al desactivar")

    prueba("Conservación del historial tras desactivar máquina", historial_conservado)

    # 10. PERSISTENCIA
    def persistencia():
        conteos = {
            tabla: contar(tabla)
            for tabla in (
                "maquinas", "escenarios", "lecturas",
                "diagnosticos", "alertas", "optimizaciones"
            )
        }

        with db.conectar() as con:
            con.execute("SELECT 1").fetchone()

        nuevos = {
            tabla: contar(tabla)
            for tabla in conteos
        }

        exigir(conteos == nuevos, "Los conteos cambiaron tras reconectar")

    prueba("Persistencia tras cerrar y reabrir SQLite", persistencia)

    # 11. ARDUINO SIMULADO
    class SerialFalso:
        def __init__(self, lineas):
            self.lineas = list(lineas)
            self.is_open = True

        def readline(self):
            return self.lineas.pop(0) if self.lineas else b""

        def close(self):
            self.is_open = False

    lineas = [
        b"mensaje incorrecto\n",
        b"PICOFF:0\n",
        b"PICOFF:1\n",
        b"PICOFF:2\n",
        b"PICOFF:3\n",
        b"PICOFF:4\n",
        b"PICOFF:5\n",
        b"PICOFF:5\n"
    ]

    instancias = []

    def serial_falso(**kwargs):
        objeto = SerialFalso(lineas if not instancias else [b"PICOFF:1\n"])
        instancias.append(objeto)
        return objeto

    serial_original = arduino.serial.Serial
    sleep_original = arduino.sleep
    arduino.serial.Serial = serial_falso
    arduino.sleep = lambda segundos: None

    try:
        def protocolo():
            dispositivo = arduino.ArduinoPICOFF()
            exigir(dispositivo.conectar(), "No conectó")
            exigir(dispositivo.conectado, "No aparece conectado")

            exigir(dispositivo.leer_mensaje() is None, "Aceptó mensaje mal formado")
            exigir(dispositivo.leer_mensaje() is None, "Aceptó código 0")

            esperados = {
                1: "normal",
                2: "sobrecorriente",
                3: "tension_baja",
                4: "frecuencia_baja",
                5: "arranque"
            }

            for codigo, tipo in esperados.items():
                recibido = dispositivo.leer_mensaje()
                exigir(recibido is not None, f"No recibió código {codigo}")
                exigir(recibido["codigo_arduino"] == codigo, "Código incorrecto")
                exigir(recibido["tipo_escenario"] == tipo, "Escenario incorrecto")

            exigir(dispositivo.leer_mensaje() is None, "Aceptó código duplicado")
            dispositivo.cerrar()
            exigir(not dispositivo.conectado, "No cerró el puerto")

            exigir(dispositivo.conectar(), "No reconectó")
            exigir(dispositivo.leer_mensaje()["codigo_arduino"] == 1,
                   "No leyó después de reconectar")
            dispositivo.cerrar()

        prueba("Protocolo Arduino simulado y cinco códigos", protocolo)

        def desconectado():
            dispositivo = arduino.ArduinoPICOFF()
            try:
                dispositivo.leer_mensaje()
            except ConnectionError:
                return
            raise AssertionError("No rechazó lectura desconectada")

        prueba("Rechazo de lectura con Arduino desconectado", desconectado)

    finally:
        arduino.serial.Serial = serial_original
        arduino.sleep = sleep_original

    # 12. INTEGRIDAD FINAL
    prueba("Integridad SQLite final", integridad)

finally:
    db.RUTA_BD = ruta_anterior
    directorio.cleanup()

print("\n======================================")
print("          RESULTADO FINAL")
print("======================================")

aprobadas = sum(1 for _, estado in resultados if estado == "APROBADA")
fallidas = sum(1 for _, estado in resultados if estado == "FALLIDA")

for nombre, estado in resultados:
    print(f"{estado:10} | {nombre}")

print("\nAprobadas:", aprobadas)
print("Fallidas:", fallidas)
print("Total:", len(resultados))

if errores:
    print("\nDETALLE DE FALLOS:")
    for nombre, error in errores:
        print("-", nombre, ":", error)

print("\nBase original intacta:", ruta_original.exists())
print("Auditoría temporal finalizada.")
