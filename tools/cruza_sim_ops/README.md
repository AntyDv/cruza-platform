# CRUZA SIM OPS 1.0.0

Motor de simulacion de eventos discretos con SimPy para operaciones de recoleccion.

## Alcance de V1
- Ejecuta rutas asignadas a vehiculos.
- Modela capacidad de carga y viajes de descarga.
- Modela tiempos de viaje, servicio y descarga.
- Modela colas por numero de bahias en instalaciones.
- Calcula carga recolectada, distancias, tiempos, descargas, esperas y horas extra.
- Emite eventos y KPI por vehiculo, parada e instalacion.
- Todos los resultados se etiquetan `SIMULATED`.

## Entrada
JSON con vehiculos, instalaciones, paradas, rutas y matriz dirigida de tiempos/distancias.
Cada conjunto de parametros operacionales incluye evidencia y aprobacion.
No inventa velocidades, tiempos de servicio, demanda, capacidades ni distancias.

## Ejecucion desde la raiz del repositorio

```powershell
$Python = ".\services\api\.venv\Scripts\python.exe"
$Module = ".\tools\cruza_sim_ops"

& $Python "$Module\cli.py" validate --config ".\ruta\scenario_ops.json"
& $Python "$Module\cli.py" run --config ".\ruta\scenario_ops.json" --output-root ".\data\simulated\operations"
```

La plantilla `scenario.template.json` es intencionalmente invalida. Debe completarse con datos aprobados.

## Salidas
- `events.csv`: cronologia de eventos discretos.
- `stop_results.csv`: tiempos y cantidades por parada.
- `vehicle_kpis.csv`: utilizacion temporal y operacional por vehiculo.
- `facility_kpis.csv`: descargas, colas y utilizacion de instalaciones.
- `run_manifest.json`: hash, version, semilla, balance de demanda y resumen.

## Supuestos de la version
- Tiempos de viaje dirigidos: A->B no implica B->A.
- Cada vehiculo usa una instalacion de descarga asignada.
- Se descarga antes de visitar una parada que excederia la capacidad.
- La descarga final se realiza antes del retorno a la base.
- No se agrega variabilidad aleatoria en V1.
- Los resultados son simulados, no mediciones de campo ni predicciones validadas.