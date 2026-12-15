# Seguimiento público de CRUZA Vecino

El contrato actual se documenta en [Vecino](../apps/neighbor-pwa/README.md). La API pública ofrece municipios, sectores, localización puntual y servicio por sector bajo la ruta /api/v1/public. El estado atendido se calcula con las paradas de la ruta programada. El GPS de la unidad se reserva a personal municipal autorizado. El siguiente diagnóstico describe la versión previa y se conserva como antecedente.

---

# CRUZA Vecino - Estado de integracion

CRUZA Vecino consulta `GET /api/v1/platform/health` para mostrar el estado real
de conectividad con FastAPI. La URL del prefijo de API se configura mediante
`VITE_API_BASE_URL`. El backend permite los origenes de Vite definidos por
`CORS_ORIGINS`.

## Endpoints backend inspeccionados

- Salud: `GET /health/live`, `GET /health/ready`,
  `GET /platform/health`.
- Territorios, sectores, puntos de recoleccion y fuentes: lectura y creacion.
- Vehiculos: `GET /vehicles`, `GET /vehicles/{vehicle_id}` y `POST /vehicles`;
  el modelo contiene datos de flota, no coordenadas ni telemetria.
- Escenarios: creacion, listado y consulta de verdad de terreno.
- Censo: bloques, resumen y GeoJSON.
- Plataforma administrativa: resumen, ejecuciones, artefactos y dashboard.

No existe endpoint de posiciones GPS ni de estado de jornada. Vecino no consulta
el catalogo de vehiculos para fingir ubicaciones, y no dibuja camiones ficticios.
Mientras no haya telemetria, indica «Sin señal GPS» y aclara que no se puede
inferir si un vehiculo esta detenido.

## Contrato backend pendiente para seguimiento

1. Endpoint autenticado para que el conductor transmita `vehicle_id`,
   coordenadas WGS84, hora de captura y precision GPS.
2. Validacion de acceso a la jornada/vehiculo y rechazo de lecturas invalidas
   o mas antiguas que la ultima posicion aceptada.
3. Consulta autorizada para Vecino de la posicion mas reciente, su hora de
   actualizacion y estado de jornada/transmision.
4. Criterio de expiracion de señal definido por backend para distinguir
   «sin señal» de «detenido»; detenido requiere estado operacional o velocidad
   respaldada por telemetria, no solo una posicion repetida.
5. ETA y notificaciones solo cuando existan calculos y eventos reales.

Hasta que se acuerden e implementen estos contratos no se debe inventar una
ruta API, mostrar posiciones simuladas ni inferir una detencion.