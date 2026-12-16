# CRUZA · Informe de integración y finalización

**15 de diciembre de 2026 · Rama develop · Entorno de calidad aislado**

El recorrido municipal, de campo y de consulta pública funciona en pruebas integradas con FastAPI y PostgreSQL/PostGIS. La preparación para un piloto con personas y vehículos reales sigue pendiente. No se instalaron cambios en producción ni se hizo una migración de la base municipal.

## 1. Estado recuperado y control de versiones

Se verificaron la rama, el respaldo original y los informes de contexto y reconciliación antes de implementar. El respaldo quedó exclusivamente en el equipo. No se restauró sobre el proyecto ni se creó otra copia masiva. Los cambios locales de las tres aplicaciones se incorporaron al desarrollo existente.

| Referencia | Evidencia |
|---|---|
| Punto de partida | `cd9812785168a2d8cd52b0a31aea86fbd012a44e` |
| Integración ya publicada al reanudar | [b50828b2](https://github.com/AntyDv/cruza-platform/commit/b50828b2dfa81b7555260ff8baea4e47b84aa8ef) |
| Árbol de dicha integración | `58a7e304728cc79d9a86fd9e0b451a2af4e96485` |
| Main, sin intervención | `c699a46dd56c7bc727921e8dd434956c7a16a671` |

En el primer intento de publicación, Git Credential Manager falló bajo el aislamiento de Windows. El conector confirmó 28 objetos únicos enviados por separado y el árbol integral. La actualización de la referencia se interrumpió por límite de uso. Al reanudar, el remoto y el repositorio local ya coincidían en b50828b2 con el mismo árbol. Se preservó esa historia sin publicar el objeto de commit alternativo.

Entre la base y b50828b2 se comprobaron las 168 diferencias, con 139 altas, 27 modificaciones y 2 bajas previas de marcadores .gitkeep. El índice al reanudar coincidía con HEAD. Se recalcularon los identificadores Git de los 332 objetos únicos de contenido y directorios del árbol de 355 entradas. Coincidieron con Git y se verificó el mismo commit mediante ls-remote y el conector. La comprobación de espacios de Git pasó.


**Publicación de los ajustes** · [Ver commit 0f5cee17](https://github.com/AntyDv/cruza-platform/commit/0f5cee17ca59bc2385b75088a10cff07077ea9b6) en develop. Se comprobó su SHA mediante GitHub y ls-remote. El gestor de credenciales de Windows funcionó fuera del aislamiento. El informe se publica en el commit de documentación posterior.

## 2. Arquitectura y funcionalidad

### API y operación municipal

FastAPI valida con Pydantic y accede a PostgreSQL con SQLAlchemy y psycopg asíncrono. PostGIS comprueba geometrías WGS84 y la pertenencia de puntos con ST_Covers. Los listados consultan puntos y geometrías en una sola operación SQL por sector. La API mantiene las rutas heredadas y publica el esquema en `/openapi.json` y la interfaz de consulta en `/docs`. Las validaciones devuelven 422 por campo sin repetir el valor recibido. Conflictos de integridad y errores de almacenamiento devuelven 409 y 503. Algunos mensajes de módulos anteriores permanecen en inglés.

Cada cuenta municipal opera dentro de un municipio. El aprovisionamiento inicial y el alta de municipios se reservan al administrador de la instalación. El POST de territorios responde 403 para cuentas municipales. ADMIN configura su municipio y administra recursos, SUPERVISOR consulta y puede cerrar su propia sesión, DRIVER solo accede al perfil, unidad, sectores autorizados, jornadas y eventos propios. Vecino utiliza una proyección pública sin cuenta.

### Conductor

React y TypeScript con Capacitor. La app recupera la sesión nativa, consulta perfil y vehículo, inicia jornada con red y asocia la programación vigente de la unidad. Sin servicio vigente se permite la jornada sin ruta heredada. La app descarga las paradas al abrir jornada y al consultar Ruta. Muestra el historial y registra posiciones, confirmaciones e incidencias. Una confirmación de sector sin parada no marca la ruta completa como atendida.

Inicio, pausa y reanudación requieren conexión. Posiciones, paradas, incidencias y cierre se encolan sin red. Se agrupan por conductor y jornada, se ordenan por hora y se reintentan en paquetes de hasta cien al volver la red, al retomar la app, manualmente o cada 20 segundos. Solo se retiran UUID reconocidos por el servidor como aceptados o duplicados. Si el servidor rechaza el lote con 409 o 422, se divide para aislar el evento incompatible y enviar el resto. Los conflictos sin solución automática se conservan para revisión. El servidor comprueba propietario, sector, parada, intervalo y pausas, y protege el lote con una transacción.

### Administración

El panel en `/api/v1/dashboard` permite gestionar el municipio y su contacto, usuarios y permisos, conductores, unidades, asignaciones, polígonos, puntos y rutas ordenadas. El calendario comprueba superposiciones, permite cancelar servicios sin iniciar y muestra estado de jornada y ventanas por sector. El administrador puede publicar un aviso o retirar su publicación conservando su fecha original de vigencia. El panel muestra jornadas, conteo de paradas, último GPS con hora, eventos, incidencias, resoluciones y auditoría. La supervisión se actualiza a demanda. La exportación JSON contiene información privada de las jornadas consultadas. Los listados de jornadas, calendario e incidencias se limitan a 100, 250 y 250 registros, respectivamente. Los cambios de estado y suspensiones conservan historial.

### Vecino

PWA con selección manual de municipio y sector o GPS puntual. La ubicación se envía por POST sin almacenarse. El mapa Leaflet usa teselas de Esri, que recibe solicitudes de la zona visible. La prueba de navegador bloquea las teselas externas y comprueba el marcador y la consulta espacial. La vista pública no incluye identificación de conductor, matrícula, coordenadas de la unidad ni texto de incidencias.

El estado del sector se calcula con las paradas del servicio. Las franjas de llegada son ventanas publicadas por el municipio, etiquetadas OFFICIAL_ESTIMATED. Se ocultan cuando caducan o se completa la atención. Se diferencia un horario transcurrido sin confirmación de una atención verificada. El cliente sondea cada 30 segundos con la aplicación abierta. La notificación del sistema depende del permiso del navegador. No hay entrega push con la app cerrada. El service worker guarda la interfaz y excluye las consultas de servicio de su caché.

### Motores

Se mantuvieron los algoritmos y adaptadores de SIM CORE, OPTIMIZER, SIM OPS y EVAL. La API y el laboratorio permiten ejecutar la generación de demanda, la optimización, la simulación operativa y la evaluación combinada con entradas JSON y resultados por municipio en `data/workspace/dashboard_runs`. Los artefactos se descargan con autorización y se restringe el directorio accesible. Se corrigieron importaciones ambiguas entre módulos y se limitaron tamaño y tiempo de ejecución interactiva. El laboratorio solo acepta SIMULATED y rechaza clases anidadas incompatibles. La operación requiere vehículos OBSERVED y excluye puntos sintéticos de las rutas. FORECAST y la preparación de datos conservan ejecución por consola. No se publican pronósticos automáticos como estimaciones municipales.

## 3. Persistencia y migraciones

Se verificó la ruta ascendente en bases PostgreSQL 18.4 nuevas, con PostGIS 3.7. La cadena `2480dc2b29b6 → src_registry01 → fleet001 → scenario001` tenía dos puntas, `driver001` y `a99afcb7e850`. La nueva revisión `operations001` las une. `notices002` añade el registro de retirada de avisos y es la única cabeza actual.

- driver001 incorpora drivers, driver_vehicle_assignments, driver_sessions, driver_shifts y driver_shift_events.
- operations001 incorpora municipal_users, municipal_sessions, operation_audit, service_routes, route_stops, service_calendar, shift_pauses, completed_stops, service_windows y public_notices. Añade municipio de procedencia a las fuentes, programación a jornadas y resolución a incidentes.
- Las restricciones únicas por servicio y parada, referencias compuestas por municipio e índices de eventos reducen duplicados e inconsistencias. Algunas claves foráneas sobre relaciones antiguas usan NOT VALID. Protegen escrituras nuevas sin dar por válidos los registros históricos.
- notices002 añade withdrawn_at sin eliminar avisos. El retiro es idempotente. Se conserva la vigencia original.
- Las fuentes históricas sin municipio deben ser revisadas antes de asignarlas. Se mantienen fuera de las consultas municipales. La capa censal espacial adicional devuelve 503 si no está instalada. No se ensayó el descenso destructivo ni la actualización de una base poblada.

## 4. Evidencia de QA

| Área | Resultado | Evidencia directa |
|---|---|---|
| Migraciones | PASS | PostgreSQL 18.4 y PostGIS 3.7 en bases nuevas. Upgrade hasta notices002 y comprobación de cabeza única. |
| FastAPI | PASS | 11 pruebas, sin omisiones en la ejecución con base dedicada. Cuatro advertencias de dependencias por TestClient y SWIG. |
| Motores | PASS | 65 pruebas de datos, integración, pronóstico, optimización, SIM CORE y SIM OPS. Tres advertencias SWIG. |
| Integración de contratos | PASS | Acceso válido e inválido, permisos, suspensión, revocación, dos municipios, asignaciones, geometría, calendario, publicación y retiro idempotente de avisos, duplicación y reversión del lote inválido, rechazos durante pausa o tras el cierre, aislamiento de artefactos. |
| Navegador | PASS | Chromium con Playwright a 390 × 844. Tres clientes sobre HTTP local real y PostGIS. Acceso municipal, aviso y retiro, SIM CORE e historial, selección manual y GPS fuera y dentro de cobertura. |
| Campo en navegador | PASS | Apertura de Ruta por primera vez sin conexión, parada e incidencia pendientes, GPS, pérdida de la respuesta después del commit real, reenvío reconocido como duplicado, una sola incidencia, avance vecinal sin datos personales, cierre sin red, reingreso y recuperación cifrada tras recarga. |
| Rendimiento puntual | PASS | 30 lecturas consecutivas del servicio público en una base de prueba pequeña. Última corrida web con p50 de 16,0 ms y p95 de 84,2 ms durante compilación concurrente. Medición descriptiva, sin umbral contratado. |
| Clientes web | PASS | Lint y compilación TypeScript/Vite de Conductor y Vecino, generación del service worker y el manifiesto PWA. Compilación del panel mediante Node y comprobación conjunta de sus scripts. |
| Código Python | PASS | Ruff para importaciones y errores F en los módulos editados, más pruebas de ejecución. |
| Android | PASS | JDK 21, SDK 36, Gradle 8.14.3. Build debug, AndroidTest, release sin firma y dos pruebas JVM de LocationPolicy. Un test instrumentado comprobó el registro privado del servicio en Android 16. |
| Dependencias | PASS con alcance limitado | npm audit en ambos clientes sin avisos tras actualizar glob bajo Workbox. Se comprobaron 78 versiones instaladas del entorno Python contra los registros de vulnerabilidades de PyPI, sin avisos activos. pip-audit no produjo un cierre comprobable antes de la interrupción. |
| Teléfono físico | BLOCKED | ADB no detectó ningún teléfono físico. El AVD de QA fue independiente del dispositivo virtual personal. |
| Firma de distribución y publicación en tienda | NOT RUN | Se requiere la identidad de firma de la organización y el destino HTTPS. |
| Producción y campo | NOT RUN | No se cambió la base operativa. No se ensayó carga multiusuario sostenida, entrega push con la PWA cerrada ni precisión en rutas municipales reales. |

### Prueba móvil completa

**PASS en Android 16, API 36, x86_64, AVD exclusivo CRUZA_QA36.** Se instalaron el APK de depuración y el APK instrumentado del corte final. La automatización por ADB y UI Automator ejercitó la interfaz nativa contra una base nueva con permisos de ubicación concedidos por el proceso de QA.

1. Se comprobó el acceso de campo y la asignación de la unidad QA-01. Una posición inyectada en el GPS del emulador llegó a la API y apareció en la jornada municipal. La pausa y la reanudación se comprobaron en la base mediante la API.
2. Se envió la app a segundo plano. Se comprobó que el servicio GPS se mantuvo en primer plano con notificación, y que una posición nueva tenía una marca de tiempo dentro del intervalo sin la app visible.
3. Se detuvo el proceso de Conductor y se comprobó que la sesión y el resumen de la ruta sobrevivían al reinicio.
4. Se desactivaron Wi-Fi y datos del AVD de prueba. Una parada quedó pendiente y la vista pública siguió en recorrido. Tras otro reinicio sin red, la parada seguía pendiente. Al reactivar ambas conexiones, la API registró exactamente un evento de confirmación y la proyección pública cambió a atendido.
5. Se verificaron el cierre de jornada en el servidor y la vuelta al acceso al cerrar sesión. Se comprobó que ambos canales de red estaban reactivados y se apagó el emulador dedicado. No se accedió a un teléfono personal.

La prueba de navegador verificó la incidencia desconectada y la pérdida de respuesta después de persistir. La prueba nativa verificó la parada desconectada, la captura GPS y los reinicios del proceso. El recorrido con ubicación simulada no valida precisión física ni comportamiento específico de fabricantes.

### Compilaciones del corte final

Se compiló desde los recursos del proyecto con un directorio temporal de Gradle para evitar limitaciones de escritura de la JVM en el aislamiento. No se clonó ni se creó otro repositorio. Se verificaron la integridad de los APK, el prefijo de API esperado y el uso de contenido mixto solo en debug. Los paquetes y las claves temporales quedaron fuera de Git.

| Archivo | Tamaño en bytes | SHA-256 |
|---|---:|---|
| app-debug.apk | 4.950.485 | `9b51c1e50681ba25da2236d77ddbe0b83ae773cf77782c7f4e11761c19db1678` |
| app-debug-androidTest.apk | 561.141 | `8f709357206e5a06da7a4e03eb9b95cab41575405c70d2b8db1bd184f3a4fc5c` |
| app-release-unsigned.apk | 3.860.999 | `18b644ec0a1281600c7b824ba4493c77ac51bad927e6177001baa5a50607db47` |

### Fallos encontrados y correcciones

- **FAIL inicial, migración y compatibilidad.** Dos cabezas Alembic, colisión de importaciones entre motores, contrato de jornada y pruebas de expiración con fechas fijas. Se unificaron revisiones, se ajustaron las importaciones y se verificaron estados y tiempos con la API.
- **FAIL inicial, navegador.** Una función global del laboratorio ocultaba la llamada de acceso municipal. También fallaron selectores, la prueba de una posición anterior a la apertura, el aviso oculto por el diálogo de incidencia y la política de eventos de Windows. Se corrigieron el ámbito de las funciones, el servidor local y las pruebas, manteniendo consultas reales al backend.
- **FAIL inicial, Android.** Hubo incompatibilidades de Java y Gradle y errores de escritura de la clave de depuración. Se usó un directorio temporal y el par de versiones validado. El hipervisor no funcionaba dentro del aislamiento, el inicio sin aceleración falló y la primera ubicación del AVD carecía de espacio. Un AVD exclusivo se inició con WHPX en la unidad del proyecto dentro de una carpeta ignorada. El primer proceso de WebView sufrió un fallo nativo de renderizado. La reapertura y los arranques posteriores permitieron ejecutar las pruebas. No se ha aislado la causa de ese primer fallo.
- **FAIL inicial, automatización móvil.** La entrada de texto por ADB requirió un canal sin terminal interactiva. Se usaron credenciales efímeras de QA sin registrarlas. Android agrupó el nombre y la cantidad de paradas en un solo botón accesible, lo que requirió comprobar el rótulo conjunto. Una recompilación con firma temporal diferente obligó a reemplazar exclusivamente los APK anteriores del emulador de QA, previa verificación de sus hashes. El servicio de ubicación conserva una advertencia de API obsoleta en la compilación.
- **Interfaz y conexión.** Se corrigió el solapamiento del panel vecinal con el mapa y la indicación fija de falta de ruta. Se agregó la descarga temprana de las paradas y se verificó la recuperación tras perder la confirmación del servidor. El calendario muestra la situación efectiva de las jornadas. Los avisos pueden retirarse sin perder su registro.

## 5. Seguridad y privacidad

- Las contraseñas se verifican mediante Argon2. El acceso administrativo usa un token aleatorio opaco. Se guarda su huella SHA-256 en el servidor y el navegador mantiene el token en memoria. Los cambios de acceso municipal invalidan sus sesiones. El cierre revoca la sesión y limpia el contenido visible.
- El JWT del conductor dura 20 minutos. Se valida algoritmo HS256, firma, emisor, audiencia, rol, expiración, identificador de sesión y conductor activo. El secreto debe tener al menos 32 bytes. Android valida también vigencia, usuario y servidor al recuperar el estado. La reautenticación conserva las operaciones pendientes de quien las creó.
- Android utiliza almacenamiento seguro nativo y deshabilita las copias automáticas. En web la cola se cifra con AES-GCM y una clave no exportable de IndexedDB. Un script malicioso en el mismo origen podría utilizar la clave. El token web no se conserva al recargar.
- Se usan parámetros SQL, validación de geometría, claves de ámbito, filtros de tenant, control de roles, cabeceras de privacidad, caché deshabilitada en la API y ocultación de parámetros de SQLAlchemy. La configuración CORS debe enumerar los orígenes exactos de la instalación. Se evita incluir coordenadas de ciudadanos en la URL. El acceso administrativo a informes JSON requiere un procedimiento local de custodia de información privada.
- El HTTP de la prueba móvil se limita al host del emulador en debug. No se utilizó una URL municipal en los builds. La distribución requiere HTTPS, firma y verificación de la configuración de destino.
- Se excluyeron entornos reales, claves de firma, respaldos, imágenes de emulador, APK, dependencias instaladas, cachés y datos privados. Se revisaron nombres y patrones de secretos en el contenido cambiado, opciones de conexión, rutas personales y registros de dependencias. Solo se incluyeron ejemplos de configuración. Una revisión por patrones y dependencias no garantiza ausencia absoluta de vulnerabilidades.

## 6. Ejecución reproducible

### API y clientes

1. Usar Python 3.12 en un entorno virtual, Node 22 o posterior, JDK 21 para Android, SDK 36 y PostgreSQL con la extensión PostGIS habilitada. Configurar en la raíz las variables documentadas en README.md, sin sobrescribir entornos locales. Proporcionar el secreto de firma por el gestor de configuración del entorno, fuera del control de versiones.
2. Para una base vacía dedicada y con PostGIS disponible, ejecutar en PowerShell desde la raíz.

```powershell
python -m pip install -r tests/requirements-qa.txt
Set-Location services/api
python -m alembic heads
python -m alembic upgrade head
python -m scripts.provision_admin --name "<municipio>" --ubigeo "<seis-digitos>" --username "<usuario>"
python -m scripts.serve
```

3. Abrir [Administración](http://127.0.0.1:8000/api/v1/dashboard). Dar de alta cuenta de campo y unidad observada, asignarlas, introducir un sector GeoJSON y puntos reales, numerar las paradas, programar la unidad y cargar la ventana estimada y los avisos. La contraseña se introduce de forma interactiva.
4. Desde la raíz, `npm --prefix apps/admin-web run build` valida y genera el panel estático. En cada cliente React configurar `VITE_API_BASE_URL` con el prefijo completo, ejecutar `npm ci`, `npm run lint`, `npm run build` y servir dist. Las instrucciones de Android se detallan en apps/operator-android/README.md.
5. Antes de intervenir una base poblada, identificar instancia y revisiones, respaldar, ensayar restauración, revisar integridad, fuentes y claves por municipio, validar la actualización en una copia y acordar la ventana de operación. No apuntar las pruebas automatizadas a una instalación con datos de trabajo.

### Pruebas

Cada prueba de integración usa una base local nueva en 127.0.0.1 con nombre prefijado por `cruza_test_`. Establecer `APP_ENV=test`, `POSTGRES_DB` y `CRUZA_TEST_DB` con el mismo nombre de base para las dos últimas, credenciales de QA y un secreto temporal de firma. Habilitar PostGIS y ejecutar Alembic sobre esa base antes de iniciar la prueba. La ausencia de CRUZA_TEST_DB omite la prueba integrada de pytest. Los datos con prefijo QA se usan únicamente en bases de prueba. No se hace limpieza destructiva de bases.

- API desde services/api con `python -m pytest -q`. Motores desde la raíz con `python -m pytest -q tools/cruza_data tools/cruza_integration tools/cruza_forecast tools/cruza_optimizer tools/cruza_sim_core tools/cruza_sim_ops`.
- Instalar Chromium con `python -m playwright install chromium`. Compilar los dos clientes web con `VITE_API_BASE_URL=http://127.0.0.1:58008/api/v1`. Ejecutar `python tests/browser_operations.py` desde la raíz. Usa los puertos locales 58008, 58009 y 58010. Las coordenadas de prueba proceden de Chromium y no son ubicaciones de personas.
- Para la prueba nativa, crear el AVD exclusivo CRUZA_QA36 y arrancarlo en el puerto 5576. Compilar Conductor con `CRUZA_EMULATOR=1` y `VITE_API_BASE_URL=http://10.0.2.2:58008/api/v1`. Ejecutar `npx cap sync android` y, en android, `.\gradlew.bat :app:assembleDebug :app:assembleDebugAndroidTest :app:testDebugUnitTest`. Instalar el APK de depuración y su prueba con ADB en ese emulador. Usar el runner `pe.cruza.conductor.test/androidx.test.runner.AndroidJUnitRunner` y ejecutar `python tests/android_operations.py` desde la raíz con Android SDK y la base de prueba configurados. Se usan GPS inyectado y permisos de prueba. Las pruebas de navegador y Android se ejecutan por separado porque comparten puertos.
- Para release, desactivar CRUZA_EMULATOR, establecer la URL HTTPS, reconstruir los recursos, repetir la sincronización y ejecutar `.\gradlew.bat :app:assembleRelease`. No almacenar las claves de distribución en Git.

## 7. Contratos HTTP

El inventario procede de app.openapi() en el código validado. Cuenta 71 operaciones en 60 rutas. Las columnas de autenticación indican la exigencia de Bearer del contrato. Las comprobaciones de rol, identidad y municipio se aplican además en el servidor. La pantalla HTML y su script se sirven en `/api/v1/dashboard` y `/api/v1/dashboard/admin.js` fuera de OpenAPI.

| Método | Ruta | Autenticación |
|---|---|---|
| GET | `/` | Pública |
| GET | `/api/v1/admin/audit` | Bearer |
| GET, POST | `/api/v1/admin/calendar` | Bearer |
| POST | `/api/v1/admin/calendar/{id}/cancel` | Bearer |
| PUT | `/api/v1/admin/calendar/{id}/estimate` | Bearer |
| GET, POST | `/api/v1/admin/drivers` | Bearer |
| PATCH | `/api/v1/admin/drivers/{id}` | Bearer |
| PUT | `/api/v1/admin/drivers/{id}/assignment` | Bearer |
| GET | `/api/v1/admin/incidents` | Bearer |
| POST | `/api/v1/admin/incidents/{id}/resolve` | Bearer |
| GET | `/api/v1/admin/me` | Bearer |
| PATCH | `/api/v1/admin/municipality` | Bearer |
| GET, POST | `/api/v1/admin/notices` | Bearer |
| POST | `/api/v1/admin/notices/{id}/withdraw` | Bearer |
| GET, POST | `/api/v1/admin/routes` | Bearer |
| GET | `/api/v1/admin/shifts` | Bearer |
| GET | `/api/v1/admin/shifts/{id}/events` | Bearer |
| GET, POST | `/api/v1/admin/users` | Bearer |
| PATCH | `/api/v1/admin/users/{id}` | Bearer |
| POST | `/api/v1/auth/admin/login` | Pública |
| POST | `/api/v1/auth/admin/logout` | Bearer |
| POST | `/api/v1/auth/driver/login` | Pública |
| POST | `/api/v1/auth/logout` | Bearer |
| GET | `/api/v1/census-population/blocks` | Bearer |
| GET | `/api/v1/census-population/blocks/geojson` | Bearer |
| GET | `/api/v1/census-population/summary` | Bearer |
| POST | `/api/v1/driver/shifts` | Bearer |
| GET | `/api/v1/driver/shifts/active` | Bearer |
| GET | `/api/v1/driver/shifts/history` | Bearer |
| POST | `/api/v1/driver/shifts/{shift_id}/events/sync` | Bearer |
| POST | `/api/v1/driver/shifts/{shift_id}/finish` | Bearer |
| POST | `/api/v1/driver/shifts/{shift_id}/pause` | Bearer |
| POST | `/api/v1/driver/shifts/{shift_id}/resume` | Bearer |
| GET | `/api/v1/driver/shifts/{shift_id}/stops` | Bearer |
| GET | `/api/v1/drivers/me` | Bearer |
| GET | `/api/v1/drivers/me/vehicle` | Bearer |
| GET | `/api/v1/health/live` | Pública |
| GET | `/api/v1/health/ready` | Pública |
| GET | `/api/v1/platform/artifact` | Bearer |
| POST | `/api/v1/platform/execute/evaluation` | Bearer |
| POST | `/api/v1/platform/execute/optimizer` | Bearer |
| POST | `/api/v1/platform/execute/sim-core` | Bearer |
| POST | `/api/v1/platform/execute/sim-ops` | Bearer |
| GET | `/api/v1/platform/health` | Pública |
| GET | `/api/v1/platform/runs` | Bearer |
| GET | `/api/v1/platform/summary` | Bearer |
| POST | `/api/v1/public/locate` | Pública |
| GET | `/api/v1/public/municipalities` | Pública |
| GET | `/api/v1/public/sectors` | Pública |
| GET | `/api/v1/public/sectors/{id}/service` | Pública |
| POST, GET | `/api/v1/scenarios` | Bearer |
| GET | `/api/v1/scenarios/{scenario_id}/truth` | Bearer |
| GET, POST | `/api/v1/sources` | Bearer |
| GET, POST | `/api/v1/territories` | Bearer |
| GET | `/api/v1/territories/{ubigeo}` | Bearer |
| GET, POST | `/api/v1/territories/{ubigeo}/sectors` | Bearer |
| GET, POST | `/api/v1/territories/{ubigeo}/sectors/{sector_id}/collection-points` | Bearer |
| GET, POST | `/api/v1/vehicles` | Bearer |
| PATCH | `/api/v1/vehicles/{id}` | Bearer |
| GET | `/api/v1/vehicles/{vehicle_id}` | Bearer |

## 8. Archivos creados, modificados y retirados

El primer bloque corresponde a b50828b2 frente al commit de referencia. El segundo registra solo los cambios posteriores a la reanudación. El propio informe se agrega por separado. A identifica alta, M modificación y D baja previa de marcador de directorio.

<details>
<summary>Integración inicial verificada · 168 rutas</summary>

```text
M	.env.example
M	.gitignore
M	README.md
A	apps/admin-web/README.md
A	apps/admin-web/admin.js
A	apps/admin-web/build.mjs
M	apps/admin-web/index.html
A	apps/admin-web/package.json
A	apps/neighbor-pwa/.env.example
A	apps/neighbor-pwa/.gitignore
D	apps/neighbor-pwa/.gitkeep
A	apps/neighbor-pwa/.oxlintrc.json
A	apps/neighbor-pwa/README.md
A	apps/neighbor-pwa/index.html
A	apps/neighbor-pwa/package-lock.json
A	apps/neighbor-pwa/package.json
A	apps/neighbor-pwa/public/cruza-logo.svg
A	apps/neighbor-pwa/src/App.css
A	apps/neighbor-pwa/src/App.tsx
A	apps/neighbor-pwa/src/components/ApiStatus.tsx
A	apps/neighbor-pwa/src/components/MapView.tsx
A	apps/neighbor-pwa/src/components/Service.tsx
A	apps/neighbor-pwa/src/index.css
A	apps/neighbor-pwa/src/lib/api.ts
A	apps/neighbor-pwa/src/lib/types.ts
A	apps/neighbor-pwa/src/main.tsx
A	apps/neighbor-pwa/tsconfig.app.json
A	apps/neighbor-pwa/tsconfig.json
A	apps/neighbor-pwa/tsconfig.node.json
A	apps/neighbor-pwa/vite.config.ts
A	apps/operator-android/.gitignore
D	apps/operator-android/.gitkeep
A	apps/operator-android/.oxlintrc.json
A	apps/operator-android/README.md
A	apps/operator-android/android/.gitignore
A	apps/operator-android/android/app/.gitignore
A	apps/operator-android/android/app/build.gradle
A	apps/operator-android/android/app/proguard-rules.pro
A	apps/operator-android/android/app/src/androidTest/java/pe/cruza/conductor/RegistrationTest.java
A	apps/operator-android/android/app/src/debug/AndroidManifest.xml
A	apps/operator-android/android/app/src/debug/res/xml/emulator_transport.xml
A	apps/operator-android/android/app/src/main/AndroidManifest.xml
A	apps/operator-android/android/app/src/main/java/pe/cruza/conductor/FieldTracking.java
A	apps/operator-android/android/app/src/main/java/pe/cruza/conductor/LocationPolicy.java
A	apps/operator-android/android/app/src/main/java/pe/cruza/conductor/MainActivity.java
A	apps/operator-android/android/app/src/main/java/pe/cruza/conductor/ShiftLocation.java
A	apps/operator-android/android/app/src/main/res/drawable-land-hdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-land-mdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-land-xhdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-land-xxhdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-land-xxxhdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-port-hdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-port-mdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-port-xhdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-port-xxhdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-port-xxxhdpi/splash.png
A	apps/operator-android/android/app/src/main/res/drawable-v24/ic_launcher_foreground.xml
A	apps/operator-android/android/app/src/main/res/drawable/cruza.xml
A	apps/operator-android/android/app/src/main/res/drawable/ic_launcher_background.xml
A	apps/operator-android/android/app/src/main/res/drawable/splash.png
A	apps/operator-android/android/app/src/main/res/layout/activity_main.xml
A	apps/operator-android/android/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml
A	apps/operator-android/android/app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml
A	apps/operator-android/android/app/src/main/res/mipmap-hdpi/ic_launcher.png
A	apps/operator-android/android/app/src/main/res/mipmap-hdpi/ic_launcher_foreground.png
A	apps/operator-android/android/app/src/main/res/mipmap-hdpi/ic_launcher_round.png
A	apps/operator-android/android/app/src/main/res/mipmap-mdpi/ic_launcher.png
A	apps/operator-android/android/app/src/main/res/mipmap-mdpi/ic_launcher_foreground.png
A	apps/operator-android/android/app/src/main/res/mipmap-mdpi/ic_launcher_round.png
A	apps/operator-android/android/app/src/main/res/mipmap-xhdpi/ic_launcher.png
A	apps/operator-android/android/app/src/main/res/mipmap-xhdpi/ic_launcher_foreground.png
A	apps/operator-android/android/app/src/main/res/mipmap-xhdpi/ic_launcher_round.png
A	apps/operator-android/android/app/src/main/res/mipmap-xxhdpi/ic_launcher.png
A	apps/operator-android/android/app/src/main/res/mipmap-xxhdpi/ic_launcher_foreground.png
A	apps/operator-android/android/app/src/main/res/mipmap-xxhdpi/ic_launcher_round.png
A	apps/operator-android/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png
A	apps/operator-android/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher_foreground.png
A	apps/operator-android/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher_round.png
A	apps/operator-android/android/app/src/main/res/values/ic_launcher_background.xml
A	apps/operator-android/android/app/src/main/res/values/strings.xml
A	apps/operator-android/android/app/src/main/res/values/styles.xml
A	apps/operator-android/android/app/src/main/res/xml/file_paths.xml
A	apps/operator-android/android/app/src/test/java/pe/cruza/conductor/LocationPolicyTest.java
A	apps/operator-android/android/build.gradle
A	apps/operator-android/android/gradle.properties
A	apps/operator-android/android/gradle/wrapper/gradle-wrapper.jar
A	apps/operator-android/android/gradle/wrapper/gradle-wrapper.properties
A	apps/operator-android/android/gradlew
A	apps/operator-android/android/gradlew.bat
A	apps/operator-android/android/settings.gradle
A	apps/operator-android/android/variables.gradle
A	apps/operator-android/capacitor.config.ts
A	apps/operator-android/index.html
A	apps/operator-android/package-lock.json
A	apps/operator-android/package.json
A	apps/operator-android/public/cruza-logo.svg
A	apps/operator-android/src/App.css
A	apps/operator-android/src/App.tsx
A	apps/operator-android/src/api/client.ts
A	apps/operator-android/src/components/BottomNav.tsx
A	apps/operator-android/src/components/EmptyState.tsx
A	apps/operator-android/src/components/GpsCard.tsx
A	apps/operator-android/src/components/Header.tsx
A	apps/operator-android/src/components/ShiftCard.tsx
A	apps/operator-android/src/config/env.ts
A	apps/operator-android/src/hooks/useGps.ts
A	apps/operator-android/src/index.css
A	apps/operator-android/src/main.tsx
A	apps/operator-android/src/screens/IncidenciasScreen.tsx
A	apps/operator-android/src/screens/JornadaScreen.tsx
A	apps/operator-android/src/screens/LoginScreen.tsx
A	apps/operator-android/src/screens/MasScreen.tsx
A	apps/operator-android/src/screens/ParadasScreen.tsx
A	apps/operator-android/src/screens/RutaScreen.tsx
A	apps/operator-android/src/services/background.ts
A	apps/operator-android/src/services/gps.ts
A	apps/operator-android/src/services/network.ts
A	apps/operator-android/src/services/secureStore.ts
A	apps/operator-android/src/services/storage.ts
A	apps/operator-android/src/services/webQueue.ts
A	apps/operator-android/src/types/index.ts
A	apps/operator-android/tsconfig.app.json
A	apps/operator-android/tsconfig.json
A	apps/operator-android/tsconfig.node.json
A	apps/operator-android/vite.config.ts
A	docs/CRUZA_VECINO_TRACKING_PENDING.md
M	services/api/app/api/router.py
M	services/api/app/api/routes/census_population.py
M	services/api/app/api/routes/census_spatial.py
M	services/api/app/api/routes/collection_points.py
A	services/api/app/api/routes/driver_auth.py
A	services/api/app/api/routes/driver_shifts.py
A	services/api/app/api/routes/municipal.py
A	services/api/app/api/routes/neighbors.py
M	services/api/app/api/routes/scenarios.py
M	services/api/app/api/routes/sources.py
M	services/api/app/api/routes/territories.py
M	services/api/app/api/routes/vehicles.py
A	services/api/app/core/access.py
M	services/api/app/core/config.py
M	services/api/app/core/database.py
A	services/api/app/core/driver_auth.py
M	services/api/app/main.py
M	services/api/app/models/__init__.py
A	services/api/app/models/driver.py
A	services/api/app/models/driver_shift.py
M	services/api/app/models/source_registry.py
M	services/api/app/platform_dashboard.py
A	services/api/app/schemas/driver.py
A	services/api/app/schemas/driver_shift.py
A	services/api/migrations/versions/driver001_conductor.py
A	services/api/migrations/versions/operations001.py
M	services/api/requirements.txt
A	services/api/scripts/provision_admin.py
A	services/api/scripts/provision_driver.py
A	services/api/scripts/serve.py
A	services/api/tests/test_driver_contract.py
M	services/api/tests/test_health.py
A	services/api/tests/test_operations.py
A	tests/browser_operations.py
A	tests/requirements-qa.txt
M	tools/cruza_sim_core/cli.py
M	tools/cruza_sim_core/generator.py
M	tools/cruza_sim_core/tests/test_sim_core.py
M	tools/cruza_sim_ops/cli.py
M	tools/cruza_sim_ops/engine.py
M	tools/cruza_sim_ops/tests/test_independent_stop_evidence.py
M	tools/cruza_sim_ops/tests/test_sim_ops.py
```

</details>

### Ajustes y pruebas posteriores

```text
M	apps/admin-web/README.md
M	apps/admin-web/admin.js
M	apps/neighbor-pwa/README.md
M	apps/neighbor-pwa/src/components/Service.tsx
M	apps/operator-android/README.md
M	apps/operator-android/src/App.tsx
M	apps/operator-android/src/screens/JornadaScreen.tsx
M	apps/operator-android/src/screens/RutaScreen.tsx
M	services/api/app/api/routes/municipal.py
M	services/api/app/api/routes/neighbors.py
M	services/api/tests/test_operations.py
M	tests/browser_operations.py
A	services/api/migrations/versions/notices002.py
A	tests/android_operations.py
A	CRUZA_FINAL_COMPLETION_REPORT.md
```

## 9. Criterios de aceptación y límites

| Criterio | Estado | Alcance |
|---|---|---|
| 1 a 3 · Backend, datos y permisos | PASS en QA | API y base aislada, dos municipios y tres perfiles. Pendiente validar datos históricos antes de una migración real. |
| 4 · Conductor | PASS en navegador y emulador | Falta la comprobación física de permisos, segundo plano, batería, GPS y pérdida prolongada de red. |
| 5 y 6 · Administración y Vecino | PASS en los recorridos probados | Operación municipal, programación, supervisión y consulta pública. No se ha probado la totalidad de combinaciones de navegador, municipio y permisos del sistema. |
| 7 a 11 · Motores, contratos, persistencia, cola y separación | PASS en QA | Se verificaron contratos positivos y negativos, aislamiento, persistencia, duplicación y marcas de origen. Un conflicto sin acuse requiere revisión. Ninguna prueba acredita precisión predictiva de campo. |
| 12 y 13 · Pruebas y builds | PASS con límites de distribución | Se verificaron builds de producción web y release sin firma. Distribución e instalación de release en teléfono físico pendientes. |
| 14 · Seguridad | Revisión ejecutada | Revisión de código, permisos, credenciales, configuración y dependencias. No constituye certificación, prueba de penetración ni revisión independiente. |
| 15 a 17 · Repositorio, documentación y entrega | Verificación en develop | Cambios revisados por rutas, informe, instrucciones y exclusiones. Sin merge hacia main ni despliegue automático. |

### Antes del piloto

1. Ensayar la migración en una restauración verificada, resolver las fuentes sin municipio, validar las referencias históricas y separar cuentas de migración y ejecución.
2. Configurar HTTPS, orígenes permitidos, custodia y rotación de secretos y política de conservación del GPS y los informes. Revisar límites de acceso y concurrencia en el servicio de despliegue.
3. Firmar un build con el destino real y probar en teléfono físico inicio con permisos concedidos y denegados, bloqueo de pantalla, ahorro de energía, reautenticación y regreso de red.
4. Medir latencia y recursos con el volumen municipal previsto. Verificar la calidad de las estimaciones y de los puntos en campo antes de comunicarlos como resultado municipal.
