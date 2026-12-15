# CRUZA OPTIMIZER V1

Motor prescriptivo CVRP/VRPTW basado en Google OR-Tools.

## Alcance de V1
- Asigna todas las paradas exactamente una vez.
- Respeta capacidad por vehiculo.
- Respeta turnos y ventanas horarias cuando se proporcionan.
- Minimiza distancia total sobre una matriz vial dirigida.
- Conserva evidencia por capacidad, turno, ubicacion, demanda, servicio y tramo vial.
- Exporta rutas, metricas por vehiculo, resumen y manifiesto con SHA-256.

## Limites explicitos
- Una salida por vehiculo; no incluye viajes multiples ni descargas intermedias.
- No genera distancias ni tiempos: la matriz debe proceder de una fuente/ruteador trazable.
- No inventa flota, demanda, horarios, instalaciones ni baseline municipal.
- OR-Tools devuelve la mejor solucion encontrada dentro del limite; no garantiza optimo global.
- No calcula ahorro de combustible o dinero sin datos reales de consumo y costos.

## Ejecucion desde la raiz de cruza-platform

```powershell
$Python = ".\services\api\.venv\Scripts\python.exe"
& $Python -m tools.cruza_optimizer.cli validate --config ".\data\optimizer\scenario.json"
& $Python -m tools.cruza_optimizer.cli run --config ".\data\optimizer\scenario.json" --out ".\data\optimization\run_v1"
```

`scenario.template.json` es intencionalmente incompleto y no se puede ejecutar. Crear un escenario solo con parametros respaldados por fuentes o aprobados como hipotesis de simulacion.

## Matriz vial

Debe contener un tramo dirigido para cada par de ubicaciones distintas. No asumir simetria: A->B puede diferir de B->A. Las diagonales se consideran cero internamente. Los tiempos se expresan en minutos y las distancias en kilometros.

## Ventanas horarias

Cada parada puede declarar `time_window` con `start_minute` y `end_minute`, medidos desde el inicio del dia. Si se omite, se usa el horizonte general de turnos. Los turnos se declaran con `shift_start_minute` y `shift_end_minute`.

## Evidencia

Cada parametro operativo requiere `SOURCE` con `origin_ref`, o `HYPOTHESIS` con `approval_ref`, justificacion, responsable y aprobacion explicita. Los fixtures de pruebas son sinteticos y no representan datos municipales.