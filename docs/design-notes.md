# Notas de diseño

## El problema de la sincronización (importante)

El motor asume que todas las pistas (cámaras y micrófonos) **empiezan en el mismo
instante**. En el navegador esto NO está garantizado: `MediaRecorder.start()` se
llama en bucle y cada uno arranca con unos ms de diferencia.

Opciones, de menor a mayor esfuerzo:

1. **Marca de sincronización (claroqueta / "clap").** Al inicio de cada grabación,
   un beep o palmada visible/audible. En post se alinean todas las pistas por ese
   pico. Es lo que hace el cine. Barato y muy robusto.
2. **Timestamps de `MediaRecorder`.** Registrar `performance.now()` justo antes de
   cada `.start()` y compensar el offset. Mejora pero no es perfecto.
3. **Sincronización por audio cruzado.** Correlación entre pistas de audio para
   hallar el desfase. Más preciso, más código.

Recomendado para el MVP: opción 1 (beep automático al grabar) + un campo de
offset por pista en la EDL para ajuste fino manual.

## Por qué una pista de audio por persona

La señal "quién habla" sale de comparar energía RMS entre micrófonos. Si todo el
audio está mezclado en una sola pista, hace falta diarización (pyannote), que es:
- pesada (modelo grande, no corre en navegador),
- menos fiable con solapes,
- otra dependencia que mantener.

Un mic por persona convierte el problema en una comparación de números. Es la
decisión de arquitectura más importante del proyecto.

## EDL como contrato

`build-edl` y `render` están separados a propósito. La EDL es el contrato entre
"decisión" y "ejecución":

- El frontend puede mostrarla, dejar editarla y re-renderizar sin recalcular.
- Se puede versionar, guardar, deshacer.
- Permite probar reglas distintas sobre la misma grabación al instante.

## Formato webm -> mp4

El navegador graba en webm (VP8/Opus). FFmpeg en el backend lo lee sin problema;
el render produce mp4 (H.264/AAC). No hace falta convertir antes de subir.

## Siguientes piezas

- **Transcripción:** Whisper en el backend -> subtítulos + "editar por texto".
- **Clips para redes:** detectar picos (risas, frases destacadas) y exportar
  fragmentos verticales 9:16.
- **Cola de jobs:** el render es lento; mover a una cola (Celery/RQ) y devolver
  progreso al frontend en vez de bloquear la petición.
