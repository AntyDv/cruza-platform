# CRUZA FORECAST V1

Predictor experimental validado exclusivamente dentro de escenarios virtuales.

## Regla metodologica
- G1: entrenamiento.
- G2: evaluacion independiente, con familia generadora y semilla distintas.
- Baseline: ultimo valor observado del contexto (naive last).
- Candidato: tendencia lineal por serie.
- El candidato solo se selecciona si mejora MAE sobre G2.
- Todos los insumos deben llevar `data_class=SIMULATED`.
- Las salidas llevan `data_class=FORECAST_SIMULATED`.
- No convierte estadisticas MINAM anuales en demanda diaria/por calle.
- No afirma precision predictiva municipal.

## Contrato CSV
Columnas obligatorias:
`series_id,step,value,scenario_id,seed,generator_family,generator_version,data_class`

## Ejecutar demo reproducible
```powershell
& ".\services\api\.venv\Scripts\python.exe" -m tools.cruza_forecast.cli demo --out ".\data\sim\forecast_demo" --horizon 7
```

## Entrenar con datasets G1/G2 del simulador
```powershell
& ".\services\api\.venv\Scripts\python.exe" -m tools.cruza_forecast.cli train --g1 ".\ruta\G1.csv" --g2 ".\ruta\G2.csv" --out ".\data\ml\forecast_v1"
```

## Generar pronostico
```powershell
& ".\services\api\.venv\Scripts\python.exe" -m tools.cruza_forecast.cli forecast --model ".\data\ml\forecast_v1\model.json" --input ".\ruta\contexto_simulado.csv" --horizon 7 --out ".\data\ml\forecast_v1\forecast.csv"
```

El adaptador al CSV concreto producido por `cruza-sim-core` debe mapear sus columnas al contrato anterior; no se asume ni se altera el esquema de SIM CORE sin inspeccionarlo.