# CRUZA EVAL V1

Orquesta OPTIMIZER y SIM OPS para comparar la secuencia baseline del escenario con la secuencia obtenida por OR-Tools.

## Ejecucion

```powershell
$Python = ".\services\api\.venv\Scripts\python.exe"
& $Python -m tools.cruza_integration.eval_cli run `
  --optimizer-config ".\data\optimizer\scenario_optimizer.json" `
  --ops-config ".\data\ops\scenario_ops.json" `
  --out ".\data\evaluation\run_v1"
```

Los dos escenarios deben ser SIMULATED y compartir exactamente la misma flota, capacidades, deposito, paradas, ubicaciones, demanda y tiempos de servicio. Los tramos usados por el plan OR-Tools deben coincidir en distancia y tiempo entre las dos matrices dirigidas.

## Salidas
- `optimizer/`: rutas OR-Tools, metricas y manifiesto.
- `sim_ops_baseline/`: simulacion de la secuencia incluida en el escenario.
- `sim_ops_optimized/`: simulacion de la secuencia OR-Tools.
- `evaluation_report.json` y `evaluation_report.md`: comparacion de KPI.
- `evaluation_manifest.json`: hashes y run IDs.

## Limites
- La comparacion es SIMULATED; no demuestra mejoras municipales reales.
- La ruta baseline no se considera oficial sin evidencia que lo demuestre.
- SIM OPS V1 no modela ventanas horarias; OPTIMIZER puede considerarlas, pero no se simulan como restriccion operacional.
- OPTIMIZER V1 no modela viajes multiples ni descargas intermedias.
- No se calculan ahorros de combustible o costos sin datos sustentados.