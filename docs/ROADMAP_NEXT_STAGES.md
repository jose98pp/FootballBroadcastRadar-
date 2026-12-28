# Hoja de ruta técnica — FootballBroadcastRadar

Este documento define las siguientes etapas después de la Etapa 3. Cada etapa incluye objetivo, alcance, arquitectura, entregables, validaciones y condiciones para considerarla terminada. La prioridad es construir un sistema de análisis broadcast asistido por IA, con corrección humana, estable en Windows 10/11 y utilizable con una NVIDIA GTX 1050.

## Estado de referencia

- **Etapas 1 y 2:** integradas en main: captura HLS/FFmpeg, perfil inicial GTX 1050, API/WebSocket, radar manual y overlay OBS.
- **Etapa 3:** fusionada en main: inspección básica de páginas públicas, detección de referencias HLS/MP4 en HTML, selector de fuente, vista previa y conexión de la fuente seleccionada al pipeline.
- **Etapas 4, 5 y 6:** implementación inicial en feature/browser-source-inspector: inspector Chromium opcional, métricas de salud de captura y tracking IoU con IDs temporales. Validación integral y pruebas Windows pendientes.
- La detección de la Etapa 3 es deliberadamente best-effort. No ejecuta JavaScript de páginas externas, no inspecciona el interior de iframes de terceros, no inicia sesión por el usuario y no evita DRM, CORS ni controles de acceso.
- La vista previa del navegador y la lectura FFmpeg son rutas separadas. Que el navegador reproduzca una fuente no garantiza que FFmpeg pueda leerla, y viceversa.
- La GTX 1050 (Pascal, sm_61) requiere un perfil conservador; no se debe activar FP16 por defecto.

---

## Etapa 4 — Navegador de adquisición y detección avanzada de fuentes

### Objetivo
Ampliar la detección a páginas que construyen el reproductor mediante JavaScript, sin convertir el sistema en un mecanismo para saltar protecciones.

### Funciones
1. Incorporar un adaptador opcional de Chromium/Playwright, instalado por separado y desactivado por defecto.
2. Abrir la página pública solicitada en un contexto aislado y temporal.
3. Observar únicamente solicitudes de medios y elementos multimedia accesibles durante la navegación normal.
4. Clasificar recursos detectados: HLS, DASH, MP4/WebM, iframe y reproductor no inspeccionable.
5. Mostrar al operador dominio, tipo, resolución/codec cuando estén disponibles, estado de acceso y compatibilidad con FFmpeg.
6. Permitir elegir una fuente y probarla antes de iniciar el análisis.
7. Cerrar el contexto del navegador y limpiar recursos al terminar la inspección.

### Arquitectura propuesta
- engine/sources/browser_inspector.py: adaptador Playwright opcional.
- engine/sources/models.py: modelo común de fuente detectada.
- server/main.py: endpoints de inspección asíncrona, progreso y cancelación.
- Panel: lista de recursos con etiquetas «analizable», «solo vista previa», «requiere permiso» o «no compatible».

### Seguridad y privacidad
- Navegador efímero, sin perfiles personales, contraseñas ni cookies persistentes.
- No exportar cookies, cabeceras de autorización ni tokens al frontend, logs o Git.
- Mantener bloqueo SSRF, validación DNS/IP, límites de redirección, tamaño y tiempo.
- No intentar resolver CAPTCHA, DRM, paywalls ni autenticación.
- Si el recurso usa DRM o un iframe inaccesible, informar la limitación y detener la extracción.

### Pruebas y aceptación
- Fixtures HTML con reproductores estáticos y scripts simulados.
- Página de prueba local controlada por el proyecto con HLS de muestra.
- Comprobar cancelación, cierre de Chromium, timeout y limpieza.
- Criterio: al menos una fuente pública HTML5/HLS generada dinámicamente se detecta en el entorno de prueba; los casos bloqueados se clasifican correctamente sin intentar eludirlos.

---

## Etapa 5 — Captura robusta, sincronización y salud de señal

### Objetivo
Convertir la fuente elegida en una entrada estable del motor y mostrar al operador si el flujo es apto para análisis.

### Funciones
1. Adaptador de entrada unificado para HLS, MP4 y, si se valida, DASH mediante FFmpeg.
2. Comprobación previa de conectividad, demuxer, códec, resolución, FPS y audio.
3. Reconexión con backoff exponencial, límite de intentos y botón de reconectar.
4. Medición de FPS real, latencia aproximada, frames perdidos, tiempo desde último frame y errores de decodificación.
5. Separar el reloj de captura del reloj de inferencia.
6. Buffer circular pequeño para desacoplar lectura, inferencia y publicación.
7. Selector de calidad/perfil: 540p bajo consumo, 720p equilibrado y 1080p solo si el equipo lo soporta.
8. Mostrar claramente si se usa NVDEC o decodificación por CPU.

### Arquitectura propuesta
- engine/capture/source_factory.py: crea el lector según tipo de fuente.
- engine/capture/health.py: métricas y watchdog.
- engine/pipeline.py: colas acotadas y política de descarte de frames antiguos.
- API: /api/source/test, /api/source/health y eventos de estado WebSocket.

### Pruebas y aceptación
- HLS con interrupciones, playlist caducada, segmento 404, MP4 local y códec no compatible.
- No acumular frames ilimitados si YOLO va más lento que la captura.
- Criterio: recuperación automática tras una interrupción temporal y estado de error accionable cuando no hay recuperación.

---

## Etapa 6 — Tracking persistente de jugadores y balón

### Objetivo
Convertir detecciones aisladas YOLO en trayectorias estables con IDs temporales.

### Funciones
1. Integrar ByteTrack como primera opción y evaluar BoT-SORT en una configuración alternativa.
2. Asociar detecciones entre frames con IDs persistentes.
3. Suavizar saltos y filtrar detecciones de baja confianza.
4. Detectar oclusiones y reidentificación con confianza explícita.
5. Mantener clases separadas: jugador, árbitro, portero y balón cuando el modelo lo permita.
6. Permitir corrección manual de ID, equipo, dorsal y clase desde el panel.
7. Mantener una capa de anotaciones humanas que prevalezca sobre la inferencia automática.
8. Exportar trayectorias con timestamps y coordenadas de imagen normalizadas.

### Modelo de datos
Cada track debe contener: track_id, clase, bbox, centro, confianza, primer/último timestamp, estado (visible/ocluido/perdido) y fuente (IA/operador).

### Rendimiento GTX 1050
- Comenzar con 960×540, inferencia 2–3 FPS y tracking entre inferencias.
- Medir VRAM y uso GPU/CPU.
- No exigir TensorRT ni FP16 como requisito.
- Probar PyTorch con una versión que incluya soporte para sm_61.

### Pruebas y aceptación
- Vídeos de entrenamiento/prueba con cámara panorámica, zoom, oclusiones y cambios de plano.
- Métricas: precisión de detección, ID switches, fragmentación y continuidad de tracks.
- Criterio: IDs estables en secuencias de prueba y opción de corrección manual sin romper el radar OBS.

---

## Etapa 7 — Clasificación de equipos, cortes de cámara y calidad broadcast

### Objetivo
Separar automáticamente los dos equipos y detectar cuándo la imagen deja de ser válida para estimar posiciones tácticas.

### Funciones
1. Muestrear colores de camiseta en regiones de torso, evitando césped, shorts y publicidad.
2. Agrupar colores dominantes y proponer Local/Visitante; árbitros y porteros quedan como clases separadas.
3. Pantalla de calibración manual de colores antes del partido.
4. Detectar cortes abruptos, repeticiones, primeros planos, tomas de público, cámaras detrás de arco y gráficos.
5. Clasificar plano como panorámico táctico, medio, primer plano, repetición o no válido.
6. Congelar o marcar como baja confianza el radar automático cuando no exista una vista táctica válida.
7. Mantener correcciones del operador como verdad de referencia durante el partido.

### Arquitectura propuesta
- engine/vision/team_classifier.py
- engine/vision/shot_classifier.py
- engine/vision/camera_motion.py
- Estado de calidad por frame: valid_for_pitch, tipo de plano y confianza.

### Pruebas y aceptación
- Vídeos con cambios de cámara y uniformes similares.
- Evaluar falsos cambios de equipo y falsos positivos de corte.
- Criterio: no proyectar posiciones tácticas automáticamente durante planos no válidos; permitir al operador reanudar o corregir.

---

## Etapa 8 — Calibración de cancha y homografía

### Objetivo
Transformar centros de jugadores y balón desde coordenadas de imagen a coordenadas normalizadas de cancha.

### Funciones
1. Herramienta para marcar puntos/ líneas de la cancha en la imagen.
2. Selección de puntos de referencia conocidos: esquinas del área, líneas de banda, línea media, círculo central y esquinas del campo cuando sean visibles.
3. Estimar matriz de homografía con OpenCV y validarla con error de reproyección.
4. Dibujar una vista de calibración y permitir ajustar puntos manualmente.
5. Recalibrar cuando cambie el plano, zoom o posición de cámara.
6. Detectar pérdida de validez de la homografía y suspender la proyección.
7. Mantener coordenadas de imagen originales junto a coordenadas de cancha; nunca sobrescribirlas.

### Modelo de coordenadas
- Imagen: x,y ∈ [0,1], origen arriba a la izquierda.
- Cancha: u,v ∈ [0,1], origen y orientación definidos por el perfil del partido.
- Cada proyección debe incluir timestamp, confianza, versión de calibración y estado válido/no válido.

### Pruebas y aceptación
- Secuencias con cámara fija/panorámica y zoom.
- Comparar puntos proyectados contra puntos de referencia marcados por operador.
- Criterio: error de reproyección dentro del umbral configurable; invalidar calibración tras cortes o movimientos que la hagan obsoleta.

---

## Etapa 9 — Métricas tácticas y posesión asistida

### Objetivo
Calcular estadísticas explicables a partir de tracks y coordenadas de cancha, manteniendo intervención humana.

### Funciones
1. Estimar jugador más cercano al balón con distancia y confianza.
2. Estimar posesión por equipo con histéresis temporal para evitar cambios frame a frame.
3. Distinguir posesión probable, disputa, balón libre y estado desconocido.
4. Calcular posiciones medias, anchura/profundidad, distancias entre líneas y mapas de calor.
5. Calcular secuencias de pases solo cuando la calidad del track sea suficiente.
6. Panel de corrección de posesión, equipo y eventos.
7. Guardar eventos con timestamp y evidencia de confianza.
8. Mostrar claramente qué métricas son automáticas, corregidas o manuales.

### Reglas de calidad
- No inferir posesión si el balón no está detectado o la homografía es inválida.
- Evitar presentar estimaciones como hechos.
- No completar huecos largos de tracking con trayectorias inventadas.

### Pruebas y aceptación
- Anotar manualmente clips de referencia.
- Comparar posesión, distancias y eventos contra anotaciones.
- Criterio: cada métrica tiene definición, confianza, fuente y mecanismo de corrección.

---

## Etapa 10 — Editor de gráficos y producción OBS

### Objetivo
Convertir los datos tácticos en gráficos de transmisión configurables.

### Funciones
1. Plantillas de alineaciones, radar, posesión, mapa de calor, jugador destacado y estadísticas.
2. Editor visual con mover, redimensionar, alinear, bloquear y duplicar objetos.
3. Colores, tipografías, escudos, nombres, dorsales y patrocinadores configurables.
4. Escenas y perfiles por partido/torneo.
5. Overlay HTML transparente con actualizaciones WebSocket.
6. Transiciones y animaciones con duración configurable y opción de reducir movimiento.
7. Integración opcional con obs-websocket para mostrar/ocultar escenas y fuentes.
8. Guardar diseños localmente y exportar/importar plantillas JSON.

### Pruebas y aceptación
- Resoluciones 1920×1080, 1280×720 y formatos verticales.
- Browser Source OBS y navegador normal.
- Criterio: gráficos legibles, sincronizados y sin afectar la fuente original ni introducir realimentación al pipeline.

---

## Etapa 11 — Gestión de partidos, grabación y exportación

### Objetivo
Organizar sesiones y permitir revisar el análisis después del directo.

### Funciones
1. Crear partido con equipos, competición, fecha, periodo y orientación del campo.
2. Guardar configuración de cámara, colores, dorsal y calibración.
3. Guardar eventos y tracks seleccionados con marcas de tiempo.
4. Exportar CSV/JSON y clips de referencia cuando el usuario tenga derecho a conservarlos.
5. Reabrir una sesión para revisar/corregir sin modificar el original.
6. Autosave y recuperación tras cierre inesperado.
7. Política configurable de retención y borrado de archivos.

### Pruebas y aceptación
- Cerrar y reabrir sesiones; validar integridad y versiones de esquema.
- No almacenar URLs firmadas, cookies ni credenciales en el historial.
- Criterio: una sesión puede recuperarse y exportarse sin depender de la fuente en directo.

---

## Etapa 12 — Seguridad, estabilidad y distribución Windows

### Objetivo
Preparar una versión instalable y segura para uso habitual.

### Funciones
1. Autenticación local para panel operador y protección de endpoints sensibles.
2. CORS restringido, CSRF donde corresponda, validación de origen WebSocket y límites de solicitudes.
3. Mantener escucha en localhost por defecto; acceso LAN solo con configuración explícita y autenticación.
4. Gestión segura de secretos y redacción de query strings sensibles en logs.
5. Actualizador con versión, backup y rollback.
6. Instalador Windows que compruebe Python/FFmpeg/driver NVIDIA y ofrezca diagnóstico.
7. Logs rotativos y exportación de diagnóstico sin tokens.
8. Pruebas automatizadas y matriz de compatibilidad GPU/códecs.
9. Perfil CPU de respaldo si CUDA no está disponible.

### Criterios de liberación
- Pruebas unitarias, integración y smoke tests en Windows 10/11.
- Prueba prolongada de captura, reconexión y overlay.
- No exponer el servicio a Internet por defecto.
- Documentación de instalación, solución de problemas, privacidad y limitaciones.
- Release versionada con notas de cambios y procedimiento de reversión.

---

## Orden recomendado de implementación

1. **Etapas 4–6:** inspector Chromium, salud de captura y tracking IoU (implementación inicial en feature/browser-source-inspector).
2. **Etapa 5:** estabilidad de captura y métricas de señal.
3. **Etapa 6:** tracking persistente.
4. **Etapa 7:** equipos y clasificación de planos.
5. **Etapa 8:** homografía y coordenadas de cancha.
6. **Etapa 9:** posesión y métricas tácticas.
7. **Etapa 10:** gráficos avanzados y control OBS.
8. **Etapa 11:** sesiones y exportación.
9. **Etapa 12:** endurecimiento, instalador y versión estable.

No conviene adelantar posesión o estadísticas antes de tener tracking, clasificación de planos y calibración suficientemente fiables. La prioridad debe ser medir calidad y confianza, no solo acumular funciones.

## Regla de ingeniería para todas las etapas

- Cada etapa se desarrolla en una rama feature/... y se propone mediante Pull Request a main.
- Mantener el radar manual como fallback en todo momento.
- Añadir pruebas y actualizar documentación en cada PR.
- No incluir pesos de modelos, grabaciones de partidos, credenciales, cookies ni URLs firmadas en Git.
- Medir rendimiento en la GTX 1050 real antes de subir resolución o FPS.
- No declarar una función terminada hasta validarla con clips reales y registrar sus limitaciones.
