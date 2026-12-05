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

- `app.py`: interfaz (Planta, Arranque antes/después, Diagnóstico, Costos)
- `core/simulador.py`: gemelo digital eléctrico (datos **simulados**)
- `core/diagnostico.py`: reglas de diagnóstico y propuestas
- `data/maquinas.csv`, `data/config.json`: máquinas, umbrales y tarifas

Los datos de consumo son simulados con parámetros de ejemplo; la tarifa y los precios se completan con fuentes reales.
