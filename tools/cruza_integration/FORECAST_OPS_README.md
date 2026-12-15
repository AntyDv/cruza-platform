# CRUZA FORECAST -> SIM OPS V1

Conecta la salida `FORECAST_SIMULATED` con el motor operacional SIM OPS sin inventar parametros de flota, rutas, tiempos o instalaciones.

## Preparar escenarios diarios

```powershell
$Python = ".\services\api\.venv\Scripts\python.exe"
$ForecastRoot = ".\data\integration\forecast_v1"

# Generar primero el CSV del horizonte futuro.
& $Python -m tools.cruza_forecast.cli forecast `
  --model "$ForecastRoot\model\model.json" `
  --input "$ForecastRoot\inputs\G2_independent.csv" `
  --horizon 7 `
  --out "$ForecastRoot\forecast.csv"

# Preparar un escenario SIM OPS por cada dia pronosticado.
& $Python -m tools.cruza_integration.ops_cli prepare-ops `
  --forecast-csv "$ForecastRoot\forecast.csv" `
  --model-json "$ForecastRoot\model\model.json" `
  --integration-manifest "$ForecastRoot\inputs\integration_manifest.json" `
  --base-ops-config ".\data\ops\scenario_ops_aprobado.json" `
  --series-map ".\data\ops\series_to_stop.json" `
  --out ".\data\integration\forecast_ops_package"
```

El `series-map` es un JSON `{ "series_id": "stop_id" }`. Puede omitirse si ambos identificadores coinciden exactamente.

Si no se proporciona `--approval-json`, se generan escenarios `PENDING_APPROVAL` y una plantilla de aprobacion. No pueden ejecutarse en SIM OPS.

## Aprobar y preparar

Completar un archivo de aprobacion real con `approval_ref`, `justification`, `owner`, `approved=true`, `approved_by` y `approved_at`, y volver a ejecutar `prepare-ops` incluyendo:

```powershell
--approval-json ".\data\ops\forecast_demand_approval.json"
```

El adaptador registra evidencia independiente para `demand_t` y conserva la evidencia original de `service_minutes`.

## Ejecutar lote

```powershell
& $Python -m tools.cruza_integration.ops_cli run-ops `
  --package ".\data\integration\forecast_ops_package" `
  --output-root ".\data\simulated\operations_forecast"
```

Se ejecuta un escenario SIM OPS por cada `step` del pronostico. Cada salida recibe `forecast_provenance.json` con model_id, step, hashes y aprobacion.

## Contratos

- El modelo debe declarar `SIMULATED` y `FORECAST_SIMULATED`.
- La fuente debe proceder de una integracion SIM CORE con G1/G2 en toneladas.
- Cada step debe contener exactamente las mismas series espaciales.
- Cada serie debe mapear a una parada operacional, sin duplicados ni faltantes.
- El pronostico no reemplaza capacidades, tiempos, rutas, distancias ni instalaciones.
- Los valores pronosticados no se ejecutan sin aprobacion explicita.