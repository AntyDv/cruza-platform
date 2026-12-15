# CRUZA SIM CORE 1.0.0

Generador determinista de demanda virtual con trazabilidad. Los resultados se escriben exclusivamente en `data/simulated/` y siempre llevan `data_class=SIMULATED`.

## Contrato

Cada escenario requiere:
- identificador, ambito, periodo y semilla;
- cantidad total y unidad explicitas;
- pesos temporales para todos los dias;
- pesos espaciales para todas las unidades;
- evidencia por parametro: SOURCE o HYPOTHESIS, justificacion, responsable, aprobacion y rango de sensibilidad.

No se crean valores por defecto, no se reparte demanda por poblacion automaticamente y no se convierten unidades. Si falta aprobacion o evidencia, el escenario no se ejecuta.

## Ejecutar

Desde la raiz del repositorio:

```powershell
$Python = ".\services\api\.venv\Scripts\python.exe"
$Module = ".\tools\cruza_sim_core"

& $Python "$Module\cli.py" validate --config ".\ruta\scenario.json"
& $Python "$Module\cli.py" run --config ".\ruta\scenario.json" --output-root ".\data\simulated"
```

La plantilla `scenario.template.json` es intencionalmente invalida hasta que se completen y aprueben sus parametros.

## Salidas

- `scenario_config.json`: snapshot de configuracion.
- `virtual_demand.csv`: demanda virtual por dia y unidad espacial.
- `run_manifest.json`: semilla, version, hash de configuracion, totales y clase de datos.

La version 1 aplica asignacion determinista con pesos explicitamente aprobados. La semilla queda registrada; no se agrega ruido aleatorio sin un parametro de variabilidad aprobado.