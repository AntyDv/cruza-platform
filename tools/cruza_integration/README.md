# CRUZA INTEGRATION V1

Adaptador explícito del contrato real de SIM CORE V1 a FORECAST V1.

## SIM CORE -> FORECAST

SIM CORE produce `virtual_demand.csv` con:
`scenario_id,run_id,seed,generator_version,data_class,date,day_index,spatial_unit_id,quantity,unit,temporal_weight,spatial_weight`

El adaptador transforma:
- `spatial_unit_id` -> `series_id`
- `day_index` -> `step`
- `quantity` -> `value`
- `scenario_id`, `seed`, `generator_version`, `data_class` -> metadatos FORECAST
- `generator_family` = `generator_version` (no se inventan familias)

G1 y G2 deben ser dos escenarios distintos, con semillas distintas, mismos IDs espaciales y misma versión SIM CORE. SIM CORE V1 es determinista y no usa perturbación aleatoria; la semilla queda registrada, no se presenta como fuente de ruido.

Se requieren al menos 4 días por unidad en G1 y 5 en G2 para la evaluación temporal actual. Ambos escenarios deben estar expresados en toneladas (`t`).

## Ejecutar

```powershell
$Python = ".\services\api\.venv\Scripts\python.exe"

# Adaptar dos ejecuciones existentes:
& $Python -m tools.cruza_integration.cli prepare-forecast `
  --g1-run ".\data\simulated\G1\<run_id>" `
  --g2-run ".\data\simulated\G2\<run_id>" `
  --out ".\data\integration\forecast_pair"

# Preparar y entrenar:
& $Python -m tools.cruza_integration.cli train-forecast `
  --g1-run ".\data\simulated\G1\<run_id>" `
  --g2-run ".\data\simulated\G2\<run_id>" `
  --out ".\data\integration\forecast_v1"
```

No crea datos, escenarios ni aprobaciones. No cambia contratos de SIM CORE ni SIM OPS.