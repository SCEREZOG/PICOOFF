# PICOFF - Backend

Backend Python para el sistema PICOFF de monitoreo, diagnóstico, análisis económico y optimización energética industrial.

## Estructura
- `core/database.py`: persistencia SQLite, máquinas, escenarios, lecturas, diagnósticos, alertas e historial.
- `core/servicio.py`: coordinación de análisis, optimización y economía.
- `core/diagnostico.py`: análisis de lecturas.
- `core/simulador.py`: generación de escenarios simulados.
- `core/economia.py`: cálculos económicos.
- `core/optimizacion.py`: recomendaciones de optimización.
- `core/arduino.py`: comunicación serial con Arduino.
- `auditoria_backend.py`: auditoría automatizada del backend.

## Instalación
Desde la raíz del repositorio:
`pip install -r requirements.txt`

Para instalar solamente la dependencia externa del backend:
`pip install -r requirements-backend.txt`

## Inicialización
```python
from core.database import iniciar_bd
iniciar_bd()
```

La base de datos se utiliza en `data/picoff.db`.

## Desarrollo sin Arduino
El análisis puede ejecutarse en modo simulación mediante `ejecutar_analisis()` de `core.servicio`. Las lecturas simuladas deben identificarse como tales.

## Verificación
Ejecutar:
`python auditoria_backend.py`

La auditoría de backend ejecuta verificaciones sobre una copia temporal de la base local.

## Integración
Consultar `CONTRATO_FRONTEND.md` para las funciones disponibles y las reglas de integración.

El backend está implementado como módulos Python importables; no expone una API HTTP/REST independiente.

## Reglas de diagnóstico

`data/config.json` define reglas en `reglas_diagnostico`. Cada entrada se indexa por el nombre de la variable de lectura y declara `unidad`, límites (`minimo`/`maximo`), o una `referencia_maquina` con tolerancia porcentual o absoluta. También declara `severidad_media_pct` y `severidad_alta_pct`, que clasifican la desviación relativa respecto al límite excedido. Las reglas específicas por tipo se agregan en `reglas_diagnostico_por_tipo`; los límites propios de cada máquina se guardan en `limites_diagnostico`. Causas físicas no se confirman desde una lectura aislada.

## Adquisición y Arduino

`ProveedorAdquisicion` define el contrato común. `ProveedorSimulado` entrega capturas con origen `simulado` y `conectado=False`; no representa un dispositivo físico. Las variables adicionales requieren declarar unidad y, opcionalmente, límites en el esquema. `ArduinoPICOFF` implementa el selector serial documentado: una línea UTF-8 `PICOFF:<código>\n`, donde 1=normal, 2=sobrecorriente, 3=tensión baja, 4=frecuencia baja y 5=arranque. Este selector elige un escenario; todavía no transmite mediciones eléctricas. El servicio advierte que sus lecturas se generan por simulación.

## Tarifas e importes

Las tarifas se cargan desde una fuente que aporte la persona usuaria. El cálculo conserva fuente, fecha de verificación, vigencia, desglose, conceptos obligatorios y parámetros del período. Tarifas vencidas, inactivas, no verificadas o incompletas producen `estimacion_parcial`; los resultados no son facturas exactas ni ahorros medidos. El catálogo CRE permanece vacío hasta incorporar una fuente comprobable.

## Pruebas

Las pruebas unitarias usan una SQLite temporal. `auditoria_backend.py` hace una copia temporal de `data/picoff.db` y no la reinicia. El adaptador de páginas depende de `pandas`; las páginas y AppTest requieren instalar las dependencias declaradas en `requirements.txt`.
