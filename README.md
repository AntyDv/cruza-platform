# CRUZA

**Plataforma de inteligencia operativa y comunicación ciudadana para la recolección municipal de residuos.**

## 1. Propósito

CRUZA busca ayudar a los vecinos a sacar sus residuos en el momento adecuado mediante ventanas estimadas de llegada de los camiones recolectores.

El sistema conecta información operativa de los vehículos con herramientas de predicción, notificaciones y supervisión municipal.

## 2. Problema

Cuando los vecinos sacan sus residuos demasiado temprano, estos pueden permanecer expuestos en la vía pública.

Esto puede provocar:
- Bolsas rotas y residuos dispersos.
- Presencia de animales y moscas.
- Malos olores.
- Deterioro de los espacios públicos.

CRUZA busca reducir este problema mediante información oportuna.

## 3. Plataformas

### Operator Android
Aplicación React y Capacitor para Android que permite
- Seguimiento GPS del vehículo durante el turno autorizado.
- Inicio y finalización de jornada.
- Confirmación sencilla de sectores atendidos.
- Sincronización de ubicaciones cuando se recupera la conectividad.

### Neighbor PWA
Plataforma vecinal para:
- Consultar el sector.
- Conocer la ventana estimada de llegada.
- Consultar avisos publicados por el municipio.
- Utilizar GPS únicamente bajo demanda.
- Consultar sin registro obligatorio.

### Admin Web
Panel municipal para:
- Gestionar sectores y vehículos.
- Configurar calendarios.
- Supervisar recorridos.
- Consultar estadísticas e incidencias.

## 4. Inteligencia del sistema

El laboratorio de Administración ejecuta SIM CORE, OPTIMIZER, SIM OPS y la evaluación combinada. Las ventanas de llegada que recibe Vecino las publica el municipio. Las herramientas de pronóstico siguen disponibles por consola. No se ha validado un pronóstico municipal con observaciones reales.

## 5. Política de datos

CRUZA distingue:

- OBSERVED: datos realmente observados.
- OFFICIAL_ESTIMATED: estadísticas y estimaciones de fuentes oficiales.
- DERIVED: información calculada.
- SIMULATED: información generada para pruebas.
- MISSING: información todavía no disponible.

Los datos simulados nunca se presentarán como observaciones reales.

## 6. Ejecución local

Se necesita Python 3.12, Node 22 o posterior y una base PostgreSQL vacía dedicada al proyecto con PostGIS habilitado. La cuenta de migraciones debe poder crear objetos en su esquema. Sobre una base existente, comprueba primero la copia y su restauración, el inventario de revisiones y la asignación de datos históricos por municipio.

Configura en la raíz un archivo local a partir de `.env.example` sin sustituir un archivo existente. Define DB_HOST, DB_PORT, POSTGRES_DB, CRUZA_APP_USER, CRUZA_APP_PASSWORD, CRUZA_DRIVER_TOKEN_SECRET y CORS_ORIGINS con los valores de tu instalación. Usa al menos 32 bytes aleatorios para la firma JWT y declara los orígenes completos en una lista JSON. No incluyas credenciales en variables VITE.

Desde la raíz y con un entorno virtual activo, ejecuta en PowerShell.

```powershell
python -m pip install -r services/api/requirements.txt
Set-Location services/api
python -m alembic heads
python -m alembic upgrade head
python -m scripts.provision_admin --name "<municipio>" --ubigeo "<seis-dígitos>" --username "<usuario>"
python -m scripts.serve
```

La consola solicita la contraseña de forma interactiva. Abre [Administración](http://127.0.0.1:8000/api/v1/dashboard) y [OpenAPI](http://127.0.0.1:8000/docs). Las instrucciones de cada cliente están en [Conductor](apps/operator-android/README.md), [Administración](apps/admin-web/README.md) y [Vecino](apps/neighbor-pwa/README.md).

## 7. Validación

Consulta las pruebas reproducibles y límites en [el informe de integración](CRUZA_FINAL_COMPLETION_REPORT.md). La puesta en servicio requiere una API HTTPS configurada, firma móvil, verificación de campo en Android y validación de datos municipales.
