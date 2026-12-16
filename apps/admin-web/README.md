# CRUZA Administración

FastAPI sirve el panel y su script en `/api/v1/dashboard`. Para crear el HTML autocontenido usa `npm run build` desde esta carpeta y sirve `dist/index.html` en el mismo origen que `/api/v1`. El panel requiere JavaScript y un navegador moderno.

Una cuenta ADMIN aprovisionada por consola puede crear supervisores de lectura y otros administradores. El alta de un municipio nuevo queda reservada al aprovisionamiento local. Configura el contacto público, registra un vehículo observado y un conductor, asígnalo y crea un sector con un polígono GeoJSON WGS84. Registra puntos reales dentro del polígono, numéralos al crear la ruta y programa la unidad. Las fechas del formulario se interpretan en la hora local de quien opera el navegador y se envían con zona horaria.

Desde Calendario publica avisos y ventanas de llegada municipales. El panel muestra las ventanas por sector y permite retirar avisos vigentes sin borrar su historial. En Jornadas pulsa Actualizar para consultar posiciones y eventos. Los informes JSON descargados contienen información operativa privada. El laboratorio solo acepta escenarios SIMULATED. Los ficheros de ejecución se separan por municipio. No utilices información personal en escenarios.
