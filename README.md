# BRÚJULA — Periódico Geopolítico Diario para Kindle (Mesquite) y KOReader

**BRÚJULA** es una edición diaria automatizada (~30–35 minutos de lectura real, entre 5.000 y 6.500 palabras todos los días de la semana) diseñada para lectura pausada en tinta electrónica (**Kindle con jailbreak vía Mesquite WAF** y **EPUB para KOReader**).

Combina análisis multiperspectiva estilo *Ground News 2.0* (doble eje político + geográfico, Detector de Humo y Traductor Diplomático) con narrativa profunda y contexto histórico-económico, presentada en una interfaz minimalista en blanco y negro puro (`#FFFFFF` / `#000000`) optimizada para evitar el *ghosting* en E-Ink.

---

## 1. Estructura del repositorio

- `config/sources.json`: 35 fuentes RSS verificadas etiquetadas por `political_bias` (`left`, `center`, `right`), `geo_lens` (`west`, `asia`, `middle_east`, `global_south`, `economics`) y `category_hint`.
- `config/editorial_config.json`: Radar Personal, Termómetro de Tono (`rigor_percent` / `irony_percent`), pesos temáticos (`-2` a `+2`) y modelo Gemini configurable.
- `backend/`: Pipeline multipaso en Python + Pydantic + `google-genai` + exportador EPUB (`ebooklib`).
- `public/data/`: Carpeta publicada en GitHub Pages (`latest.json`, `index.json`, `story_memory.json`, `brujula_hoy.epub` y últimos 7 días en `archive/YYYY-MM-DD.json`).
- `kindle-app/`: WebApp nativa de Mesquite (`index.html`, `style.css`, `app.js`, `qr.js`, `config.xml`, `menu.json`, `launch.sh`, `icon.png`) + simulador de escritorio (`preview.html`).
- `.github/workflows/daily_edition.yml`: Automatización diaria a las `05:30 UTC` y despliegue a GitHub Pages.
- `.github/workflows/feedback_dispatch.yml`: Sincronización opcional de votos (`+ de esto` / `Me da igual`) desde el Kindle hacia `editorial_config.json`.

---

## 2. Prueba local sin gastar cuota de API (`--mock`)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# 1. Generar edición completa de prueba (~6.300 palabras) y EPUB
python -m backend.main --mock

# 2. Verificar tests del backend y compatibilidad estricta Kindle (ES5 / WebKit antiguo)
pytest -v
node tests/check_kindle_compat.mjs

# 3. Abrir el simulador de Kindle en escritorio
python3 -m http.server 8090
```

Abre en tu navegador:
`http://localhost:8090/kindle-app/preview.html`

En el simulador puedes alternar entre **600×800** (Kindle Paperwhite 1/2 / Basic) y **1072×1448** (Paperwhite / Oasis), activar/desactivar el filtro monocromo E-Ink y recargar el JSON generado por `--mock`.

---

## 3. Despliegue 100% gratuito en GitHub + GitHub Pages

1. Sube este repositorio a tu cuenta de GitHub (público o privado).
2. Ve a **Settings → Secrets and variables → Actions** y crea el secreto:
   - `GEMINI_API_KEY`: tu clave gratuita de Google AI Studio.
3. Ve a **Settings → Pages → Build and deployment** y selecciona **Source: GitHub Actions**.
4. Ve a **Actions → Edición Diaria de Brújula → Run workflow** para lanzar tu primera edición (puedes marcar `mock: true` en una prueba rápida o dejarlo en `false` para generar la edición real del día con Gemini).
5. Tu periódico quedará publicado cada mañana (~05:30 UTC) en:
   - JSON principal: `https://<tu-usuario>.github.io/<tu-repo>/data/latest.json`
   - EPUB diario: `https://<tu-usuario>.github.io/<tu-repo>/data/brujula_hoy.epub`

> **Personalización:** edita `config/editorial_config.json` para añadir tus temas en `radar_personal` o ajustar el balance rigor/ironía en `tone_thermometer`.

---

## 4. Instalación en Kindle con Jailbreak (KUAL + Mesquite WAF)

1. Conecta el Kindle por USB al ordenador.
2. Crea la carpeta `/mnt/us/extensions/brujula/` en el Kindle.
3. Copia dentro:
   - `kindle-app/menu.json` → `/mnt/us/extensions/brujula/menu.json`
   - `kindle-app/launch.sh` → `/mnt/us/extensions/brujula/launch.sh`
   - Todo el contenido de `kindle-app/` → `/mnt/us/extensions/brujula/app/`
4. Expulsa el Kindle de forma segura, abre **KUAL** y pulsa **Brújula — Periódico Diario**.
5. La primera vez, abre **Ajustes** en la barra superior e introduce tu URL base de GitHub Pages:
   `https://<tu-usuario>.github.io/<tu-repo>`
   Pulsa **Guardar ajustes**. Las ediciones quedan cacheadas en `localStorage` (hasta 7 días) para leer en modo avión.

---

## 5. Uso en KOReader (EPUB automático)

Cada ejecución genera `/public/data/brujula_hoy.epub` con tabla de contenidos completa, tipografía de prensa y cajas adaptadas a tinta electrónica.

Puedes descargarlo directamente desde el navegador a tu Kindle/tablet usando:
`https://<tu-usuario>.github.io/<tu-repo>/data/brujula_hoy.epub`

---

## 6. Funciones del puente Kindle ↔ Móvil (opcionales)

- **QR Fuentes (100% offline):** dentro de cualquier artículo o del Dossier, pulsa `QR Fuentes (Offline)` para mostrar códigos QR vectoriales generados localmente en JavaScript (`qr.js`) y abrir los artículos originales escaneando con el móvil.
- **Enviar al móvil (`ntfy.sh`):** en **Ajustes**, indica un nombre de canal privado de `ntfy.sh` (por ejemplo `brujula-lector-9421`) y suscríbete desde la app **ntfy** en iOS/Android. Al pulsar `Enviar al móvil`, recibirás titular, resumen y enlaces al instante.
- **Afinidad (`+ de esto` / `Me da igual`):** siempre se guarda localmente en `localStorage`. Si además introduces tu repositorio (`usuario/brujula`) y un Fine-grained PAT con permiso `Contents: Read & Write` (para disparar `repository_dispatch`), tus votos ajustarán automáticamente `config/editorial_config.json` en GitHub.
