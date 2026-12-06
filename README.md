# PICOFF

Diagnóstico eléctrico inteligente para plantas industriales: mide (o simula) tensión, corriente, frecuencia y factor de potencia por máquina, detecta problemas, propone soluciones y calcula costos. Objetivo central: **bajar los picos de demanda**.

Hackathon de Automatización Industrial 4.0 · IEEE UPB · 5 y 6 de diciembre de 2026.
Equipo: Soledad, Noelia y Helen.

## Cómo correrlo (Windows)

```powershell
pip install -r requirements.txt
py -m streamlit run app.py
```

## Estructura

- `app.py`: entrada; arma el contexto y la navegación entre páginas
- `paginas/`: pantallas (1 Planta, 2 Monitoreo, 3 Diagnóstico, 4 Optimización, 5 Análisis económico, 6 Alertas e historial)
- `components/contexto.py`: escenario (barra lateral), simulación, diagnóstico y guardado, compartidos por todas las páginas
- `components/semaforo.py`, `components/tarjetas.py`: semáforo de estado y piezas visuales
- `core/simulador.py`: lectura simulada por máquina y escenario (normal, sobrecorriente, tensión baja, frecuencia baja, arranque)
- `core/diagnostico.py`: reglas de diagnóstico por lectura
- `core/servicio.py`: flujo completo (lectura → diagnóstico → guardado) y estimaciones
- `core/optimizacion.py`, `core/economia.py`: recomendaciones, factura y ahorro estimados
- `core/arranque.py`: simulación segundo a segundo del arranque simultáneo y escalonado
- `core/database.py`: base SQLite (`data/picoff.db`, local, no se sube)
- `data/maquinas.csv`, `data/config.json`: máquinas, umbrales y tarifas

## Ficha técnica por máquina (`data/maquinas.csv`)

| Columna | Unidad | Prioridad | Si está vacía |
|---|---|---|---|
| `nombre`, `funcion` | — | Obligatorio | — |
| `potencia_kw` | kW (HP × 0,746) | Obligatorio | — |
| `tension_v` | V | Obligatorio | `tension_nominal_v` de config.json |
| `fases` | 1 o 3 | Obligatorio | 3 |
| `frecuencia_hz` | Hz | Obligatorio | `frecuencia_nominal_hz` de config.json |
| `corriente_nominal_a` | A | Muy importante | Se calcula: P / (√3 · V · cos φ · η) |
| `cos_phi` | — | Muy importante | — |
| `eficiencia_pct` | % | Recomendado | 100 % (subestima la corriente) |
| `factor_arranque` | veces I nominal | Recomendado | — |
| `tipo_arranque` | directo, estrella-triangulo, arrancador-suave, variador | Recomendado | directo |
| `horas_dia` | h/día | Obligatorio para economía | No entra en la energía mensual |
| `produccion_kg_h` | kg/h | Recomendado | — |

Los valores actuales son **de ejemplo** (eficiencias típicas IE2); se reemplazan con las placas reales.

Los datos de consumo son simulados con parámetros de ejemplo; la tarifa y los precios se completan con fuentes reales.
