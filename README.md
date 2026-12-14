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
Aplicación Android nativa para:
- Seguimiento GPS del vehículo durante el turno autorizado.
- Inicio y finalización de jornada.
- Confirmación sencilla de sectores atendidos.
- Sincronización de ubicaciones cuando se recupera la conectividad.

### Neighbor PWA
Plataforma vecinal para:
- Consultar el sector.
- Conocer la ventana estimada de llegada.
- Recibir avisos progresivos.
- Utilizar GPS únicamente bajo demanda.
- Consultar sin registro obligatorio.

### Admin Web
Panel municipal para:
- Gestionar sectores y vehículos.
- Configurar calendarios.
- Supervisar recorridos.
- Consultar estadísticas e incidencias.

## 4. Inteligencia del sistema

### Motor predictivo
Estima ventanas de llegada de los vehículos por sector.

### Motor prescriptivo
Determina cuándo conviene informar al vecino y cuándo debe abstenerse de enviar una notificación por falta de confianza.

### Aprendizaje
Compara predicciones con eventos observados y permite evaluar futuras mejoras.

## 5. Política de datos

CRUZA distingue:

- OBSERVED: datos realmente observados.
- OFFICIAL_ESTIMATED: estadísticas y estimaciones de fuentes oficiales.
- DERIVED: información calculada.
- SIMULATED: información generada para pruebas.
- MISSING: información todavía no disponible.

Los datos simulados nunca se presentarán como observaciones reales.

## 6. Arquitectura inicial

Propuesta técnica:
- Android nativo: Kotlin.
- Interfaz Android: Jetpack Compose.
- Backend: Python + FastAPI.
- Base de datos: PostgreSQL + PostGIS.
- Vecinos: aplicación web progresiva.
- Administración: aplicación web.

Las tecnologías propuestas se validarán mediante decisiones arquitectónicas documentadas.

## 7. Alcance inicial

La primera versión se enfocará en:
1. Aplicación del operador.
2. Registro de ubicación del vehículo.
3. Confirmación de sectores.
4. Backend y almacenamiento.
5. Plataforma vecinal.
6. Simulación operacional.
7. Predicción de ventanas.
8. Notificaciones.

La optimización avanzada de rutas queda como posible evolución y no sustituye el objetivo principal.

## 8. Validación

Etapas:
1. Simulación en laboratorio.
2. Validación real en modo sombra.
3. Piloto controlado con vecinos.
4. Replicación en otros sectores y municipios.

## 9. Estado

Proyecto en fase de preparación técnica y desarrollo inicial.

No se declara todavía precisión predictiva real ni implementación municipal.

---

CRUZA | Proyecto de ingeniería y emprendimiento tecnológico.
