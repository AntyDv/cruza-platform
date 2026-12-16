# CRUZA Conductor

React y TypeScript con Capacitor. Requiere Node 22 o posterior, una cuenta de conductor y una unidad activa del mismo municipio. Configura la URL completa del prefijo de FastAPI en `VITE_API_BASE_URL` antes de compilar. En producción utiliza HTTPS. El token de 20 minutos se vincula al servidor y al conductor.

## Ejecución web

Ejecuta `npm ci`, `npm run lint`, `npm run build` y `npm run dev`. Incluye el origen web en CORS. En el navegador la sesión se pierde al recargar. La cola se cifra con AES-GCM y una clave no exportable de IndexedDB del mismo origen. Un script malicioso en ese origen podría acceder a ella. En Android se utiliza el almacenamiento seguro nativo. Evita equipos compartidos.

## Android

Con JDK 21, SDK Android 36 y el prefijo HTTPS configurado, ejecuta desde esta carpeta en PowerShell.

```powershell
npm ci
npm run build
npx cap sync android
Set-Location android
.\gradlew.bat testDebugUnitTest assembleDebug assembleRelease
```

La sincronización genera la configuración de complementos antes de invocar Gradle. Para una prueba local del emulador se permite el host 10.0.2.2 por HTTP únicamente en debug, con `CRUZA_EMULATOR=1` al sincronizar. Desactiva esa variable y vuelve a compilar y sincronizar con HTTPS para release. La firma de distribución se configura fuera de Git.

## Campo

Inicia sesión y autoriza el GPS. Inicia jornada con conexión. La app descarga las paradas al abrir la jornada y las actualiza al consultar Ruta. La programación vigente de la unidad determina la ruta. La pantalla Paradas permite confirmar sectores, pero solo la confirmación de una parada programada cuenta para el avance de esa ruta. Pausa y reanudación requieren conexión. La captura se suspende al pausar, cerrar o vencer la sesión. El servicio de ubicación con notificación requiere una jornada iniciada en primer plano y permisos vigentes. El cierre forzado de la aplicación puede interrumpirlo.

Sin red se guardan posiciones, incidencias, confirmaciones y cierre. El cliente reintenta por jornada en lotes de hasta cien. Se retiran solo los identificadores que la API confirma como aceptados o duplicados. Un conflicto conserva el evento original, aísla el registro rechazado y permite reenviar el resto. Verifica hora, servicio y permisos antes de reintentar. No borres los datos de la app mientras haya pendientes.
