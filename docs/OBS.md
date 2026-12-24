# Integración con OBS Studio

1. Ejecuta el motor en el PC que recibe la señal HLS o en un equipo accesible por la red local.
2. Añade en OBS una fuente Navegador.
3. URL: http://127.0.0.1:8765/overlay/?view=obs
4. Resolución: 1920 × 1080.
5. Mantén la señal original del partido como fuente principal.
6. Añade el overlay como una fuente separada encima de la señal.

El motor lee la URL HLS original en paralelo. No configures como entrada del motor la salida final de OBS que ya contiene el radar: produciría realimentación.

Para un segundo PC, configura un enlace privado de red local y cambia el host de la URL del Browser Source. No abras el puerto directamente a Internet sin autenticación.
