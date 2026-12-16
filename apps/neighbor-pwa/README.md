# CRUZA Vecino

Ejecuta `npm ci`, `npm run lint`, `npm run build` y `npm run preview`. Configura `VITE_API_BASE_URL` antes de compilar y el origen de la PWA en `CORS_ORIGINS`. Sirve `dist` por HTTPS para instalar la PWA y habilitar geolocalización y avisos. En desarrollo se admite localhost.

La consulta es pública. Se puede elegir municipio y sector o solicitar GPS de forma puntual. El mapa usa teselas de Esri de la zona visible y mantiene su atribución. La ubicación se envía por POST a la API para intersectar el polígono, sin persistir coordenadas ciudadanas. No se publican datos identificativos ni la trayectoria del conductor.

Los avisos municipales se consultan cada 30 segundos con la aplicación abierta. Una retirada municipal deja de mostrarse en la siguiente consulta. La etiqueta de horario transcurrido indica que aún falta confirmación del servicio. Las notificaciones del sistema dependen del permiso del navegador. El service worker guarda archivos de interfaz. Al perder conexión, el servicio informa que faltan datos actuales. La hora se muestra en America/Lima.
