import json
import importlib.util
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

import core.database as db
from core.diagnostico import analizar_lectura
from core.economia import calcular_factura
from core.optimizacion import generar_recomendaciones
from core.servicio import calcular_estimacion_economica, ejecutar_analisis, ejecutar_optimizacion, consultar_historial_optimizaciones
from core.simulador import generar_lectura
from core.adquisicion import CapturaSensor


MAQUINA = {
    "codigo": "T-1", "nombre": "Motor de prueba", "area": "Prueba",
    "potencia_kw": 5, "tension_nominal_v": 380, "fases": 3,
    "frecuencia_nominal_hz": 50, "corriente_nominal_a": 10,
    "factor_potencia": .9, "tipo_arranque": "directo",
    "factor_arranque_min": 4, "factor_arranque_max": 7,
    "horas_operacion_dia": 8,
}


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original = db.RUTA_BD
        db.RUTA_BD = Path(self.temp.name) / "test.db"
        db.iniciar_bd()
        self.maquina_id = db.registrar_maquina(dict(MAQUINA))

    def tearDown(self):
        db.RUTA_BD = self.original
        self.temp.cleanup()

    def registrar_tarifa(self, *, vigente_hasta=None, verificada=True, valor=0.5, categoria="Industrial"):
        return db.registrar_tarifa({
            "empresa": "Industria Demo", "distribuidora": "Distribuidora A",
            "categoria": categoria, "nivel_tension": "MT",
            "vigencia_desde": "2025-01-01", "vigencia_hasta": vigente_hasta,
            "fuente": "Factura aportada por usuario", "resolucion": "DOC-1",
            "verificada": verificada, "conceptos_requeridos": ["energia", "fijo"]
        }, [
            {"codigo": "energia", "nombre": "Energía", "tipo": "energia", "base_calculo": "energia_kwh", "valor": valor, "unidad": "Bs/kWh"},
            {"codigo": "fijo", "nombre": "Cargo fijo", "tipo": "fijo", "base_calculo": "periodo", "valor": 12, "unidad": "Bs/período"},
        ])

    def test_migraciones_repetibles_e_integridad(self):
        db.iniciar_bd(); db.iniciar_bd()
        with db.conectar() as con:
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(con.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0], 4)

    def test_crud_validacion_y_conservacion_historial(self):
        with self.assertRaises(ValueError): db.registrar_maquina({**MAQUINA, "codigo": "bad", "factor_potencia": 1.2})
        with self.assertRaises(ValueError): db.actualizar_maquina(self.maquina_id, {"corriente_nominal_a": float("inf")})
        result = ejecutar_analisis(self.maquina_id)
        self.assertEqual(result["lectura"]["origen_dato"], "simulado")
        before = len(db.consultar_historial(self.maquina_id))
        self.assertTrue(db.desactivar_maquina(self.maquina_id))
        self.assertEqual(len(db.consultar_historial(self.maquina_id)), before)
        self.assertEqual(len(db.listar_maquinas(solo_activas=False)), 1)

    def test_ejecutar_analisis_normaliza_ficha_y_conserva_maquina_original(self):
        resultado = ejecutar_analisis(self.maquina_id)
        self.assertAlmostEqual(resultado["lectura"]["corriente_a"], 8.0)
        maquina = db.listar_maquinas(solo_activas=True)[0]
        self.assertEqual(maquina["corriente_nominal_a"], 10)
        self.assertEqual(maquina["tension_nominal_v"], 380)

    def test_ejecutar_analisis_calcula_corriente_faltante_desde_ficha(self):
        datos = {**MAQUINA, "codigo": "T-2", "corriente_nominal_a": None,
                 "eficiencia_pct": 90}
        maquina_id = db.registrar_maquina(datos)
        resultado = ejecutar_analisis(maquina_id)
        corriente_nominal = 5000 / (3 ** 0.5 * 380 * .9 * .9)
        self.assertAlmostEqual(resultado["lectura"]["corriente_a"], corriente_nominal * .8, places=2)
        self.assertIsNone(next(m for m in db.listar_maquinas() if m["id"] == maquina_id)["corriente_nominal_a"])

    def test_analisis_arduino_y_persistencia_de_diagnosticos(self):
        from core.servicio import ejecutar_analisis_arduino
        from core.arduino import ArduinoPICOFF
        arduino = ArduinoPICOFF()
        arduino.leer_mensaje = lambda: {"codigo_arduino": 2, "tipo_escenario": "sobrecorriente"}
        resultado = ejecutar_analisis_arduino(arduino, self.maquina_id)
        self.assertEqual(resultado["origen_seleccion"], "arduino")
        self.assertEqual(resultado["escenario"]["codigo_arduino"], 2)
        self.assertTrue(resultado["diagnosticos"])
        persistidos = db.consultar_diagnosticos(maquina_id=self.maquina_id)
        self.assertTrue(persistidos)
        self.assertEqual(persistidos[0]["lectura_id"], resultado["lectura"]["id"])

    def test_simulacion_y_diagnostico(self):
        lectura = generar_lectura(MAQUINA, "sobrecorriente", 2)
        self.assertEqual(lectura["origen_dato"], "simulado")
        self.assertAlmostEqual(lectura["energia_kwh"], lectura["potencia_activa_kw"] * 2, places=2)
        hallazgos = analizar_lectura(MAQUINA, lectura)
        self.assertTrue(any(x["variable_afectada"] == "Corriente" and x["valor_detectado"] > x["valor_referencia"] for x in hallazgos))
        with self.assertRaises(ValueError): generar_lectura(MAQUINA, "inventado")
        with self.assertRaises(ValueError): generar_lectura({**MAQUINA, "corriente_nominal_a": float("nan")})
        with self.assertRaises(ValueError): generar_lectura(MAQUINA, duracion_h=float("inf"))
        from core.simulador import ficha
        ficha_csv = {"tension_v": 380, "fases": 3, "cos_phi": .9,
                     "eficiencia_pct": None, "potencia_kw": 5,
                     "corriente_nominal_a": None, "frecuencia_hz": 50}
        with self.assertRaises(ValueError):
            ficha(ficha_csv, {"frecuencia_nominal_hz": 50, "multiplicador_arranque": {}})

    def test_diagnostico_configurable_unidades_y_limites_por_maquina(self):
        maquina = {**MAQUINA, "limites_diagnostico": {
            "potencia_reactiva_kvar": {
                "minimo": 0, "maximo": 2, "unidad": "kVAr",
                "severidad_media_pct": 0, "severidad_alta_pct": .5,
                "recomendacion": "Revisar lectura reactiva con instrumento calibrado."
            }
        }}
        resultados = analizar_lectura(maquina, {"potencia_reactiva_kvar": 3, "origen_dato": "real"})
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]["unidad"], "kVAr")
        self.assertEqual(resultados[0]["valor_detectado"], 3)
        self.assertFalse(resultados[0]["causa_confirmada"])
        self.assertEqual(resultados[0]["origen_dato"], "real")
        self.assertIn("no confirma", resultados[0]["causa_probable"])
        self.assertEqual(analizar_lectura(MAQUINA, {"corriente_a": None}), [])
        with self.assertRaises(ValueError):
            analizar_lectura(MAQUINA, {"corriente_a": float("inf")})
        with self.assertRaises(ValueError):
            analizar_lectura(MAQUINA, {"corriente_a": 2}, {"corriente_a": {"minimo": 4, "maximo": 3, "unidad": "A", "severidad_media_pct": 0, "severidad_alta_pct": 1}})

    def test_captura_sensor_configurable_y_simulada_no_fisica(self):
        from core.adquisicion import ProveedorSimulado
        with self.assertRaises(ValueError):
            CapturaSensor("sensor-2", {"vibracion_mm_s": None}, esquema={"vibracion_mm_s": {"unidad": "mm/s"}})
        proveedor = ProveedorSimulado(
            lambda: {"vibracion_mm_s": 2.4},
            esquema={"vibracion_mm_s": {"unidad": "mm/s", "minimo": 0, "maximo": 10}},
            requeridas=("vibracion_mm_s",),
        )
        captura = proveedor.leer()
        self.assertFalse(proveedor.conectado)
        self.assertEqual(captura.origen_dato, "simulado")
        self.assertEqual(captura.unidades["vibracion_mm_s"], "mm/s")

    def test_optimizaciones_guardado_atomico(self):
        analisis = ejecutar_analisis(self.maquina_id)
        existentes = len(db.consultar_optimizaciones())
        validas = [{"estrategia": "válida", "demanda_antes_kw": 4},
                   {"estrategia": "inválida", "demanda_antes_kw": float("nan")}]
        with self.assertRaises(ValueError):
            db.guardar_optimizaciones(analisis["escenario"]["id"], validas)
        self.assertEqual(len(db.consultar_optimizaciones()), existentes)

    def test_escenario_simulado_guarda_en_transaccion_o_hace_rollback(self):
        from datetime import datetime
        inicio = datetime(2026, 1, 1)
        with db.conectar() as con:
            escenarios_antes = con.execute("SELECT COUNT(*) FROM escenarios").fetchone()[0]
            lecturas_antes = con.execute("SELECT COUNT(*) FROM lecturas").fetchone()[0]
        with self.assertRaises(ValueError):
            db.guardar_escenario_simulado(False, {}, [{"maquina": "inexistente"}], [], inicio)
        with db.conectar() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM escenarios").fetchone()[0], escenarios_antes)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM lecturas").fetchone()[0], lecturas_antes)
        escenario_id = db.guardar_escenario_simulado(False, {}, [{
            "maquina": "T-1", "t": 0, "tension_v": 380, "corriente_a": 8,
            "frecuencia_hz": 50, "cos_phi": .9, "potencia_kw": 4.7,
            "potencia_kva": 5.2, "potencia_kvar": 2.2,
        }], [], inicio)
        registros = db.consultar_historial(limite=10)
        self.assertEqual(registros[0]["escenario_id"], escenario_id)
        self.assertEqual(registros[0]["origen_dato"], "simulado")

    @unittest.skipUnless(importlib.util.find_spec("pandas"), "Requiere pandas para la simulación de planta")
    def test_hallazgo_diagnostico_simulado_se_guarda_y_aparece_en_historial(self):
        import pandas as pd
        from datetime import datetime
        from core.simulador import simular_arranque, totales_planta
        from core.diagnostico import diagnosticar

        raiz = Path(__file__).resolve().parents[1]
        config = json.loads((raiz / "data" / "config.json").read_text(encoding="utf-8"))
        config["duracion_simulacion_s"] = 2
        maquinas = pd.DataFrame([{
            "id": "T-1", "nombre": MAQUINA["nombre"], "area": "Prueba",
            "tension_v": 380, "fases": 3, "cos_phi": .9,
            "eficiencia_pct": 90, "potencia_kw": 5,
            "corriente_nominal_a": 10, "frecuencia_hz": 50,
            "tipo_arranque": "directo", "factor_arranque": 1,
            "limites_diagnostico": {},
        }])

        lecturas = simular_arranque(maquinas, config, fallas={"sobrecorriente": "T-1"})
        self.assertTrue((lecturas["origen_dato"] == "simulado").all())
        hallazgos = diagnosticar(lecturas, totales_planta(lecturas), maquinas, config)
        self.assertTrue(hallazgos)
        hallazgo = hallazgos[0]
        self.assertTrue({"tipo_anomalia", "severidad", "recomendacion"} <= set(hallazgo))
        self.assertEqual(hallazgo["tipo_anomalia"], hallazgo["problema"])

        inicio = datetime(2026, 1, 1)
        escenario_id = db.guardar_escenario_simulado(
            False, {"sobrecorriente": "T-1"}, lecturas, hallazgos, inicio
        )
        historial = db.leer_historial(escenario_id)
        self.assertEqual(len(historial["escenarios"]), 1)
        self.assertGreater(len(historial["lecturas"]), 0)
        self.assertGreater(len(historial["alertas"]), 0)
        self.assertEqual(historial["alertas"].iloc[0]["problema"], hallazgo["tipo_anomalia"])

    def test_tarifa_no_verificada_o_concepto_obligatorio_faltante_es_parcial(self):
        tarifa_id = db.registrar_tarifa({
            "empresa": "Industria Demo", "distribuidora": "Distribuidora A",
            "categoria": "Industrial", "nivel_tension": "MT", "vigencia_desde": "2025-01-01",
            "fuente": "Documento pendiente de contraste", "verificada": False,
            "conceptos_requeridos": ["energia", "impuesto"],
        }, [{"codigo": "energia", "nombre": "Energía", "tipo": "energia",
             "base_calculo": "energia_kwh", "valor": 0.5, "unidad": "Bs/kWh"}])
        factura = calcular_estimacion_economica({
            "tarifa_id": tarifa_id, "energia_kwh": 10, "periodo": "2025-03-01"
        })["factura"]
        self.assertEqual(factura["estado"], "estimacion_parcial")
        self.assertIn("fuente_tarifaria_no_verificada", factura["conceptos_faltantes"])
        self.assertIn("impuesto", factura["conceptos_faltantes"])

    def test_alertas_y_optimizacion_persisten(self):
        result = ejecutar_analisis(self.maquina_id, "sobrecorriente")
        self.assertTrue(result["diagnosticos"])
        alerts = db.consultar_alertas(maquina_id=self.maquina_id)
        self.assertTrue(alerts)
        self.assertTrue(db.actualizar_estado_alerta(alerts[0]["alerta_id"], "resuelta", "Revisada"))
        opt = generar_recomendaciones(10, 100, 1, 4, 2, .5, 3,
                                      factor_potencia_actual=.8,
                                      factor_potencia_objetivo=.95,
                                      potencia_activa_kw=10)
        opt_id = db.guardar_optimizacion(result["escenario"]["id"], opt["recomendaciones"][-1])
        saved = db.consultar_optimizaciones(limite=10)
        self.assertTrue(any(x["id"] == opt_id and "supuestos" in x["metadatos_json"] for x in saved))
        self.assertIn("compensacion_reactiva_kvar_estimada", opt["recomendaciones"][-1])

    def test_flujo_completo_analisis_optimizacion_historial(self):
        analisis = ejecutar_analisis(self.maquina_id, "sobrecorriente", duracion_h=1)
        parametros = {"energia_actual_kwh": 100, "demanda_actual_kw": 10,
                      "potencia_vacio_kw": 1, "horas_vacio": 4,
                      "reduccion_demanda_kw": 2, "origen_datos": analisis["origen_dato"]}
        optimizacion = ejecutar_optimizacion(analisis["escenario"]["id"], parametros)
        self.assertGreater(optimizacion["cantidad_recomendaciones"], 0)
        historial = consultar_historial_optimizaciones(analisis["escenario"]["id"])
        self.assertEqual(historial["cantidad"], optimizacion["cantidad_recomendaciones"])
        diagnosticos = db.consultar_diagnosticos(maquina_id=self.maquina_id)
        self.assertTrue(diagnosticos[0]["detalle"])
        self.assertEqual(diagnosticos[0]["origen_dato"], "simulado")
        with db.conectar() as con:
            registro = con.execute(
                "SELECT lectura_id FROM diagnosticos WHERE id=?", (diagnosticos[0]["id"],)
            ).fetchone()
            self.assertEqual(registro["lectura_id"], analisis["lectura"]["id"])
            alerta = con.execute("SELECT id FROM alertas WHERE diagnostico_id=?", (diagnosticos[0]["id"],)).fetchone()
            self.assertIsNotNone(alerta)
        economia = calcular_estimacion_economica({
            "energia_kwh": 100, "demanda_kw": 10, "origen_lecturas": "simulado",
            "periodo": "2025-03-01", "escenario_id": analisis["escenario"]["id"],
            "maquina_ids": [self.maquina_id],
        })
        self.assertEqual(economia["referencias"]["escenario_id"], analisis["escenario"]["id"])
        historial_economico = db.consultar_historial_economico()
        self.assertEqual(historial_economico[0]["parametros"]["escenario_id"], analisis["escenario"]["id"])
        self.assertEqual(len(consultar_historial_optimizaciones(analisis["escenario"]["id"])["optimizaciones"]), optimizacion["cantidad_recomendaciones"])

    def test_tarifa_desglose_integracion_y_snapshot(self):
        tarifa_id = self.registrar_tarifa()
        respuesta = calcular_estimacion_economica({
            "tarifa_id": tarifa_id, "energia_kwh": 100, "demanda_kw": 8,
            "origen_lecturas": "real", "periodo": "2025-03-01"
        })
        factura = respuesta["factura"]
        self.assertEqual(factura["estado"], "estimacion")
        self.assertEqual(factura["total_estimado_bs"], 62)
        self.assertEqual(factura["origen_lecturas"], "real")
        self.assertEqual(factura["fuente"], "Factura aportada por usuario")
        historico = db.consultar_historial_economico()
        self.assertEqual(historico[0]["id"], respuesta["historial_id"])
        self.assertEqual(historico[0]["resultado"]["desglose"][0]["valor_unitario"], .5)

    def test_tarifas_faltantes_vencidas_y_categoria(self):
        self.registrar_tarifa(vigente_hasta="2025-01-31")
        response = calcular_estimacion_economica({
            "empresa": "Industria Demo", "distribuidora": "Distribuidora A",
            "categoria": "Industrial", "nivel_tension": "MT",
            "periodo": "2025-03-01", "energia_kwh": 20
        })["factura"]
        self.assertEqual(response["estado"], "estimacion_parcial")
        self.assertIn("tarifa_vencida_o_fuera_de_vigencia", response["conceptos_faltantes"])
        self.registrar_tarifa()
        self.registrar_tarifa(valor=0.8, categoria="Comercial")
        self.assertEqual(len(db.consultar_tarifas(categoria="Industrial", fecha="2025-03-01")), 1)
        self.assertEqual(len(db.consultar_tarifas(categoria="Comercial", fecha="2025-03-01")), 1)
        self.assertEqual(len(db.consultar_tarifas(categoria="Residencial", fecha="2025-03-01")), 0)
        comercial = calcular_estimacion_economica({
            "empresa": "Industria Demo", "distribuidora": "Distribuidora A",
            "categoria": "Comercial", "nivel_tension": "MT",
            "periodo": "2025-03-01", "energia_kwh": 10
        })["factura"]
        self.assertEqual(comercial["desglose"][0]["valor_unitario"], .8)
        faltante = calcular_factura(20, tarifa_energia_bs_kwh=None)
        self.assertEqual(faltante["estado"], "estimacion_parcial")
        self.assertIn("tarifa_energia", faltante["conceptos_faltantes"])

    def test_validaciones_economicas_y_rollback(self):
        with self.assertRaises(ValueError): calcular_factura(-1)
        with self.assertRaises(ValueError): calcular_factura(1, origen_lecturas="inventado")
        with self.assertRaises(ValueError): db.registrar_tarifa({"empresa": "X"}, [])
        with self.assertRaises(ValueError): db.registrar_tarifa({
            "empresa":"X", "distribuidora":"D", "categoria":"I", "nivel_tension":"MT",
            "vigencia_desde":"2026-02-01", "vigencia_hasta":"2026-01-01", "fuente":"doc"
        }, [])
        before = db.consultar_tarifas(incluir_vencidas=True)
        with self.assertRaises(sqlite3.IntegrityError):
            db.guardar_analisis_completo(999999, "normal", {"origen_dato":"simulado"}, [], "Rollback")
        self.assertEqual(len(db.consultar_tarifas(incluir_vencidas=True)), len(before))

    @unittest.skipUnless(importlib.util.find_spec("pandas"), "Requiere pandas para validar el adaptador de tablas de planta")
    def test_interfaz_sensor_y_adaptador_frontend(self):
        import pandas as pd
        from core.simulador import simular_arranque, totales_planta
        from core.diagnostico import diagnosticar
        maquinas = pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "maquinas.csv")
        import json
        config = json.loads((Path(__file__).resolve().parents[1] / "data" / "config.json").read_text(encoding="utf-8"))
        db.iniciar_bd(maquinas)
        lectura = simular_arranque(maquinas, {**config, "duracion_simulacion_s": 3}, fallas={})
        self.assertTrue((lectura["origen_dato"] == "simulado").all())
        self.assertFalse(totales_planta(lectura).empty)
        hallazgos = diagnosticar(lectura, totales_planta(lectura), maquinas, config)
        if hallazgos:
            self.assertTrue(all({"detalle", "causa", "propuesta"} <= set(h) for h in hallazgos))
        escenario = db.crear_escenario(False, {}, __import__("datetime").datetime.now())
        db.guardar_lecturas(lectura, escenario, __import__("datetime").datetime.now())
        db.guardar_alertas(hallazgos, escenario, __import__("datetime").datetime.now())
        historial = db.leer_historial(escenario)
        self.assertEqual(len(historial["lecturas"]), len(lectura))
        self.assertFalse(historial["escenarios"].empty)
        with db.conectar() as con:
            enlazados = con.execute("SELECT COUNT(*) FROM diagnosticos WHERE escenario_id=? AND lectura_id IS NOT NULL", (escenario,)).fetchone()[0]
            self.assertEqual(enlazados, len(hallazgos))

    def test_optimizacion_sin_tarifas_no_fabrica_importes(self):
        from core.optimizacion import generar_recomendaciones
        respuesta = generar_recomendaciones(10, 100, 1, 5, 2)
        self.assertEqual(respuesta["estado"], "estimacion_parcial")
        self.assertIsNone(respuesta["recomendaciones"][0]["ahorro_estimado_bs"])
        self.assertIn("tarifa_potencia", respuesta["conceptos_faltantes"])


if __name__ == "__main__":
    unittest.main()
