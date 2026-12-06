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

La auditoría de entrega realizada aprobó 25 de 25 pruebas.

## Integración
Consultar `CONTRATO_FRONTEND.md` para las funciones disponibles y las reglas de integración.

El backend está implementado como módulos Python importables; no expone una API HTTP/REST independiente.
