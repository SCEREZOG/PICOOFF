# CONTRATO DE INTEGRACIÓN FRONTEND - PICOFF

## 1. Responsabilidades
El backend está desarrollado en Python y se encuentra en `core/`.
El frontend debe integrarse con estos módulos. No es necesario tener un Arduino físico para desarrollar ni probar las pantallas.

## 2. Inicialización
Antes de consultar o guardar información, inicializar la base de datos:

```python
from core.database import iniciar_bd
iniciar_bd()
```

La base de datos se crea/utiliza en `data/picoff.db`.

## 3. Funciones principales disponibles

### Máquinas - core.database
```python
from core.database import (
    listar_maquinas,
    registrar_maquina,
    actualizar_maquina,
    desactivar_maquina
)
```
- `listar_maquinas(solo_activas=True)`
- `registrar_maquina(datos)`
- `actualizar_maquina(maquina_id, datos)`
- `desactivar_maquina(maquina_id)`

Las máquinas se desactivan lógicamente. No deben eliminarse físicamente: se conserva su historial.

### Análisis y simulación - core.servicio
```python
from core.servicio import (
    ejecutar_analisis,
    ejecutar_analisis_arduino,
    ejecutar_optimizacion,
    calcular_estimacion_economica,
    comparar_escenarios_economicos,
    consultar_historial_optimizaciones
)
```
- `ejecutar_analisis(maquina_id, tipo_escenario='normal', duracion_h=1.0, codigo_arduino=None)`
- `ejecutar_analisis_arduino(arduino, maquina_id, duracion_h=1.0)`
- `ejecutar_optimizacion(escenario_id, parametros)`
- `calcular_estimacion_economica(parametros)`
- `comparar_escenarios_economicos(factura_antes, factura_despues)`
- `consultar_historial_optimizaciones(escenario_id=None, limite=500)`

Para desarrollar sin Arduino, utilizar `ejecutar_analisis()`. Los datos generados por el simulador deben identificarse como simulados, no como mediciones eléctricas reales.

### Consultas e historial - core.database
```python
from core.database import (
    consultar_historial,
    consultar_alertas,
    consultar_diagnosticos,
    consultar_optimizaciones,
    actualizar_estado_alerta
)
```
- `consultar_historial(maquina_id=None, limite=500)`
- `consultar_alertas(estado=None, maquina_id=None, limite=500)`
- `consultar_diagnosticos(maquina_id=None, severidad=None, limite=500)`
- `consultar_optimizaciones(escenario_id=None, limite=500)`
- `actualizar_estado_alerta(alerta_id, estado, observacion=None)`

### Otros módulos
- Diagnóstico: `from core.diagnostico import analizar_lectura`
- Simulador: `from core.simulador import generar_lectura`
- Economía: `from core.economia import calcular_factura, comparar_facturas`
- Optimización: `from core.optimizacion import generar_recomendaciones`

## 4. Arduino: integración opcional
El módulo `core.arduino` ya está incluido. No se necesita el dispositivo para desarrollar el frontend.

```python
from core.arduino import ArduinoPICOFF

arduino = ArduinoPICOFF(puerto="COM3")
```
La conexión física debe probarse cuando esté disponible el Arduino. Cerrar la conexión al terminar mediante `arduino.cerrar()`.

## 5. Reglas para el frontend
- No duplicar la lógica de negocio del backend.
- No acceder directamente a tablas SQLite desde las pantallas; utilizar las funciones de `core`.
- Mantener el historial de máquinas desactivadas.
- Mostrar claramente cuándo una lectura es simulada.
- Gestionar errores y validar los datos antes de enviarlos.
- No asumir nombres de campos ni estructuras de retorno: revisar las funciones y validaciones del módulo antes de construir formularios o gráficos.
- No modificar las firmas de las funciones del backend sin coordinarlo con quien lo desarrolló.

## 6. Dependencias y ejecución
Desde la raíz del proyecto, instalar las dependencias generales del proyecto con:
`pip install -r requirements.txt`

Para el backend aislado:
`pip install -r requirements-backend.txt`

Inicializar la base de datos con `iniciar_bd()` antes de operar.

## 7. Alcance de esta entrega
Este repositorio contiene el backend Python y el módulo de comunicación Arduino. El frontend debe integrarse en el mismo proyecto Python. No es una API HTTP/REST independiente.
