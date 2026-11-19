# Shorts automáticos para YouTube

Cada día, sin que hagas nada:

1. **Ideas y guion.** Claude escribe guiones nuevos de 30 a 45 segundos sobre el tema del canal, sin repetir los ya publicados. Sin clave de Claude se usan los 16 guiones del banco (`banco.py`).
2. **Voz.** Una voz neuronal en español (gratuita, de Microsoft) lee el guion.
3. **Vídeo.** Se genera un vídeo vertical de 1080×1920: fondo animado, frase grande sincronizada con la voz y barra de progreso.
4. **Subida.** Se sube a tu canal como privado y con fecha. YouTube lo publica solo a la hora fijada: 2 al día, a las 13:30 y a las 20:00.
5. **Reserva.** Siempre quedan 4 vídeos de reserva en la cola por si un día falla algo.

Todo lo generado se guarda en la carpeta `Shorts/`, junto al proyecto. Esa carpeta no se sube nunca a GitHub.

```
Shorts/
├── config.json         ← ajustes (se crea solo la primera vez)
├── client_secret.json  ← credenciales de Google (paso 2)
├── token.json          ← permiso de tu canal (se crea en el paso 3)
├── cola/               ← vídeos listos para subir (guion.json + video.mp4)
├── subidos/            ← los que ya están en YouTube
├── fallidos/           ← los que dieron error, para revisarlos
├── historial.json      ← qué se ha subido y cuándo se publica
└── registro.log        ← qué ha pasado en cada ejecución
```

---

## Puesta en marcha (una sola vez, unos 15 minutos)

### 1. Instalar

Haz doble clic en **`Instalar Shorts.bat`**.

### 2. Crear las credenciales de Google

1. Entra en <https://console.cloud.google.com/> con la cuenta de Google del canal.
2. Arriba, en el selector de proyectos, pulsa **Proyecto nuevo**. Ponle de nombre, por ejemplo, «Shorts» y créalo.
3. Ve a **APIs y servicios → Biblioteca**, busca **YouTube Data API v3** y pulsa **Habilitar**.
4. Ve a **APIs y servicios → Pantalla de consentimiento de OAuth** (también aparece como *Google Auth Platform*):
   - Tipo de usuario: **Externo**.
   - Nombre de la aplicación: «Shorts». Pon tu correo en los dos campos de correo.
   - En **Público**, pulsa **Publicar aplicación** para pasarla a «En producción».
     Si la dejas en «Prueba», el permiso caduca cada 7 días y la subida automática deja de funcionar.
5. Ve a **Credenciales → Crear credenciales → ID de cliente de OAuth**:
   - Tipo de aplicación: **Aplicación de escritorio**.
   - Pulsa **Crear** y luego **Descargar JSON**.
6. Cambia el nombre del archivo descargado a **`client_secret.json`** y muévelo a la carpeta **`Shorts/`**. Si la carpeta no existe aún, abre una vez `Shorts.bat` y ciérralo.

### 3. Conectar tu canal

Abre **`Shorts.bat`** y elige **1. Conectar mi canal de YouTube**. Se abrirá el navegador:

- Elige la cuenta del canal.
- Google avisará de que la aplicación no está verificada. Es normal, porque la aplicación es tuya: pulsa **Configuración avanzada → Ir a Shorts**.
- Marca los permisos y acepta.

### 4. Probar

En `Shorts.bat`, elige **2. Crear un vídeo de prueba**. Se crea un vídeo que no se sube a YouTube, y se abre para que lo veas.

### 5. Activar Claude para tener ideas infinitas (opcional, recomendado)

En `Shorts.bat`, elige **6. Guardar mi clave de Claude**. Es la misma clave que usa UJI Study Assistant; si ya la guardaste allí, no hace falta repetirlo.

Cada lote de guiones cuesta unos céntimos. Sin clave, el programa usa el banco de 16 guiones y avisa en el registro cuando se acaban.

### 6. Activar la publicación automática

En `Shorts.bat`, elige **5. Activar la tarea diaria automática**. Cada día a las 10:00 el programa crea los vídeos que falten y programa los del día.

El PC tiene que estar encendido y con tu sesión iniciada a esa hora. Si a esa hora estaba apagado, al día siguiente simplemente sigue donde lo dejó.

---

## ⚠️ Importante: la auditoría de la API de YouTube

YouTube bloquea como **privados** los vídeos subidos desde proyectos de API nuevos hasta que Google revisa el proyecto. Mientras tanto:

- Los vídeos se suben bien, pero se quedan privados y **no** se publican solos a su hora.
- Puedes hacerlos públicos a mano desde YouTube Studio.

Para quitar el bloqueo, rellena el formulario **«YouTube API Services – Audit and Quota Extension Form»**. Búscalo con ese nombre o entra desde la página de cuotas de la API en Google Cloud.

- Explica que es una herramienta propia para subir y programar vídeos en **tu propio canal**.
- Indica que solo la usa una persona.
- Es gratis y suele tardar unos días o semanas.

En el mismo formulario puedes pedir más cuota. La cuota gratuita es de 10.000 unidades al día, y cada subida gasta unas 1.600, así que da para unos 6 vídeos al día.

---

## Ajustes (`Shorts/config.json`)

| Ajuste | Para qué sirve | Por defecto |
|---|---|---|
| `tema` | De qué va el canal. Claude escribe a partir de esto: cámbialo para cambiar de nicho. | Datos curiosos + trucos de estudio |
| `publico` | A quién van dirigidos los vídeos. | Estudiantes y curiosos de 16 a 30 años |
| `nombre_canal` | Texto que aparece abajo en el vídeo, por ejemplo `@tucanal`. | Vacío |
| `hashtags` | Hashtags que se añaden a la descripción. | `#shorts` y otros |
| `voz` | `es-ES-AlvaroNeural` (hombre), `es-ES-ElviraNeural` (mujer), `es-MX-JorgeNeural`… | Alvaro |
| `velocidad_voz` | Velocidad de la voz, por ejemplo `+15%` (más rápida) o `-5%` (más lenta). | `+8%` |
| `videos_por_dia` | Cuántos vídeos se publican cada día. Máximo unos 6 por la cuota de la API. | 2 |
| `horas_publicacion` | Horas de publicación, en hora local. | `["13:30", "20:00"]` |
| `programar` | `false`: se publica en cuanto se sube, con la privacidad de `privacidad`. | `true` |
| `cola_minima` | Cuántos vídeos se mantienen preparados en reserva. | 4 |
| `contenido_sintetico` | Activa la etiqueta de YouTube de «contenido alterado o sintético». | `false` |
| `fuente` | Ruta a un archivo `.ttf` para usar otra tipografía. | Arial Black |

Si quieres revisar un vídeo antes de que salga, mira la carpeta `Shorts/cola/`: todo lo que borres de ahí no se sube. Los ya programados se pueden cambiar o borrar en YouTube Studio hasta su hora de publicación.

## Órdenes (para usuarios avanzados)

```
Shorts.bat               menú
Shorts.bat diario        lo que hace la tarea diaria
Shorts.bat generar -n 5  crear 5 vídeos para la cola
Shorts.bat subir         subir y programar lo que toque
Shorts.bat estado        ver cola, programados y configuración
Shorts.bat prueba --ia   vídeo de prueba con un guion nuevo de Claude
```

## Consejos para que el canal funcione

- **Revisa los datos de vez en cuando.** Cada guion guarda en `guion.json` un campo `fuente` que indica dónde comprobarlo. Claude tiene instrucciones de usar solo hechos sólidos, pero puede equivocarse.
- **Monetización.** YouTube puede no aceptar en el Programa de Partners los canales de contenido «repetitivo o producido en masa». Para monetizar, conviene variar los temas y añadir de vez en cuando vídeos tuyos o con tu toque personal.
- **Prueba distintas horas** en `horas_publicacion` y mira en YouTube Studio a qué hora funcionan mejor tus vídeos.
