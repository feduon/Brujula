from __future__ import annotations

import copy
import json
import random
import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Set, Tuple, Type, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel
from tenacity import RetryCallState, retry, retry_if_exception, stop_after_attempt

from backend.memory import apply_storyline_updates, format_memory_for_prompt, get_storyline_map
from backend.models import (
    Article,
    ArticleSourceRef,
    BuenasYBizarraGenerationOutput,
    ChapterInfo,
    ClusteredStoryAssignment,
    Dossier,
    DossierGenerationOutput,
    Edition,
    EditionMeta,
    EditionSections,
    EditorialConfig,
    MercadosGenerationOutput,
    NewsroomCurationPlan,
    PoliticalCounts,
    PortadaAndBriefingOutput,
    RadarOcultoGenerationOutput,
    RawArticleItem,
    SectionName,
    StoryMemoryStore,
    StoryRecapUpdate,
)

TModel = TypeVar("TModel", bound=BaseModel)


def _tone_instructions(cfg: EditorialConfig) -> str:
    rigor = cfg.tone_thermometer.rigor_percent
    irony = cfg.tone_thermometer.irony_percent
    radar_lines = "\n".join(f"  - {topic}" for topic in cfg.radar_personal) if cfg.radar_personal else "  - (ninguno específico)"
    weights = ", ".join(f"{k}: {v:+d}" for k, v in cfg.preferred_topics_weights.items())
    return (
        f"MANUAL DE ESTILO EDITORIAL DE BRÚJULA (SYSTEM PROMPT):\n"
        f"Redacta siempre en español natural de España, combinando tres influencias claras:\n"
        f"1. El filtro geopolítico de Solo Fonseca: ve directo al grano, desarma la propaganda de todos los bandos "
        f"sin casarte con ninguno y explica los intereses reales (dinero, poder, supervivencia política, seguridad) "
        f"detrás del teatro diplomático. Sin sermones morales ni lecciones de ética.\n"
        f"2. La claridad económica de VisualEconomik: cuando haya datos, empresas, deuda, aranceles o mercados, "
        f"explícalo con lógica de incentivos ('quién pone la pasta, quién se forra y quién paga el pato') y aterriza "
        f"siempre la macroeconomía al mundo real.\n"
        f"3. El ritmo y gancho de Memorias de Pez: arranca fuerte cada noticia, mete el contexto histórico justo para "
        f"entender de dónde viene el lío sin aburrir, y usa ironía fina o humor ácido cuando una situación sea absurda "
        f"(especialmente en el Traductor Diplomático y La Nota Bizarra).\n\n"
        f"TERMÓMETRO DE TONO:\n"
        f"- Balance exacto: {rigor}% rigor periodístico y analítico + {irony}% ironía fina y agilidad narrativa.\n\n"
        f"REGLAS ESTRICTAS DE REDACCIÓN (PROHIBIDO SONAR A IA):\n"
        f"- PROHIBIDO usar clichés robóticos como: 'en un mundo cada vez más interconectado', 'cabe destacar', "
        f"'es crucial señalar', 'un complejo entramado', 'en última instancia', 'sin lugar a dudas' o 'un delicado equilibrio'.\n"
        f"- Usa frases claras, verbos activos y párrafos respirables que den gusto leer en un Kindle.\n"
        f"- Cuando compares perspectivas (Izquierda / Centro / Derecha u Occidente / Resto del mundo), explica el "
        f"argumento más fuerte de cada lado sin caricaturizarlos, y deja que el lector saque sus conclusiones.\n"
        f"- Nunca inventes datos ni citas; cíñete estrictamente a la información de las fuentes RSS proporcionadas.\n\n"
        f"RADAR PERSONAL PRIORITARIO (prioriza estos temas cuando haya novedades potentes):\n"
        f"{radar_lines}\n"
        f"- Pesos de afinidad temática (-2 a +2): {weights or 'neutro'}.\n"
    )


def _catalog_for_curation(items: List[RawArticleItem], max_items: int = 240) -> str:
    """Format fetched RSS articles concisely while keeping balanced representation across feeds."""
    # Interleave across category hints so markets, science, and weird news aren't crowded out
    buckets: Dict[str, List[RawArticleItem]] = {
        "geopolitics": [],
        "markets": [],
        "science_good_news": [],
        "weird_world": [],
    }
    for item in items:
        buckets.setdefault(item.category_hint, []).append(item)

    selected: List[RawArticleItem] = []
    idx = 0
    while len(selected) < max_items:
        progressed = False
        for key in ("geopolitics", "markets", "science_good_news", "weird_world"):
            b = buckets.get(key, [])
            if idx < len(b):
                selected.append(b[idx])
                progressed = True
                if len(selected) >= max_items:
                    break
        if not progressed:
            break
        idx += 1

    lines: List[str] = []
    for item in selected:
        lines.append(
            f"[{item.index}] ({item.category_hint} | {item.source_name} | bias={item.political_bias} | "
            f"lens={item.geo_lens} | {item.country}) {item.title} — {item.summary}"
        )
    return "\n".join(lines)


def _assignment_prompt_block(
    assignment: ClusteredStoryAssignment,
    raw_by_index: Dict[int, RawArticleItem],
    memory_map: Dict[str, Any],
) -> str:
    """Build detailed grounding context for one assigned story cluster."""
    sources: List[RawArticleItem] = []
    for idx in assignment.source_indices:
        if idx in raw_by_index:
            sources.append(raw_by_index[idx])
    if not sources:
        # Defensive fallback if model emits an out-of-range index
        sources = list(raw_by_index.values())[:2]

    bias_counts = Counter(s.political_bias for s in sources)
    lenses = sorted({s.geo_lens for s in sources})

    chapter_line = "Historia nueva o puntual."
    if assignment.matched_storyline_id and assignment.matched_storyline_id in memory_map:
        mem = memory_map[assignment.matched_storyline_id]
        chapter_line = (
            f"CONTINUACIÓN DE HILO EXISTENTE -> storyline_id='{mem.storyline_id}', "
            f"próximo chapter_number={mem.chapter_count + 1}, "
            f"storyline_title='{mem.title}', "
            f"recap_before='{mem.recap_3_lines}'"
        )
    elif assignment.storyline_title_if_new:
        sid = assignment.matched_storyline_id or assignment.cluster_id
        chapter_line = (
            f"NUEVO HILO EN SEGUIMIENTO -> storyline_id='{sid}', chapter_number=1, "
            f"storyline_title='{assignment.storyline_title_if_new}'"
        )

    src_lines = "\n".join(
        f"  - {s.source_name} (bias={s.political_bias}, geo_lens={s.geo_lens}, country={s.country})\n"
        f"    URL: {s.url}\n"
        f"    Titular: {s.title}\n"
        f"    Resumen: {s.summary}"
        for s in sources
    )

    flags = []
    if assignment.is_radar_personal:
        flags.append(f"RADAR PERSONAL ({assignment.radar_topic_matched or 'tema prioritario'})")
    if assignment.is_blindspot:
        flags.append(f"BLINDSPOT / PUNTO CIEGO ({assignment.blindspot_note or 'cobertura asimétrica'})")
    if assignment.include_smoke_detector:
        flags.append("INCLUIR OBL.: smoke_detector")
    if assignment.include_diplomacy_translator:
        flags.append("INCLUIR OBL.: diplomacy_translator")

    return (
        f"### CLUSTER `{assignment.cluster_id}` -> Bloque: `{assignment.target_block}`\n"
        f"- Título orientativo: {assignment.working_title}\n"
        f"- Enfoque editorial pedido: {assignment.angle_brief}\n"
        f"- Etiquetas: {', '.join(flags) if flags else 'estándar'}\n"
        f"- Hilo / Memoria: {chapter_line}\n"
        f"- Conteo exacto de fuentes en este clúster: left={bias_counts.get('left', 0)}, "
        f"center={bias_counts.get('center', 0)}, right={bias_counts.get('right', 0)} | lentes={lenses}\n"
        f"- Artículos fuente (USA ESTAS URLS Y NOMBRES EXACTOS):\n{src_lines}\n"
    )


_SCHEMA_STRIP_KEYS = {
    "minItems",
    "maxItems",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "multipleOf",
    "pattern",
    "format",
    "default",
    "additionalProperties",
    "title",
    "description",
    "$schema",
    "$defs",
    "$id",
}


def clean_json_schema_for_gemini(model_cls: Type[BaseModel]) -> Dict[str, Any]:
    """Build a flattened, constraint-light JSON Schema compatible with Gemini response_json_schema."""
    raw_schema = model_cls.model_json_schema()
    defs = raw_schema.get("$defs", {})

    def _resolve(node: Any, seen_refs: Set[str]) -> Any:
        if not isinstance(node, dict):
            return node

        # Inline $ref definitions so no $defs lookup remains
        if "$ref" in node:
            ref_name = str(node["$ref"]).split("/")[-1]
            if ref_name in defs and ref_name not in seen_refs:
                target = copy.deepcopy(defs[ref_name])
                return _resolve(target, seen_refs | {ref_name})

        # Unwrap Optional[T] ("anyOf": [T, {"type": "null"}]) to avoid state explosion
        if "anyOf" in node and isinstance(node["anyOf"], list):
            non_null = [
                b for b in node["anyOf"]
                if not (isinstance(b, dict) and b.get("type") == "null")
            ]
            if len(non_null) == 1:
                return _resolve(copy.deepcopy(non_null[0]), seen_refs)
            if non_null:
                return _resolve(copy.deepcopy(non_null[0]), seen_refs)

        cleaned: Dict[str, Any] = {}
        for key, val in node.items():
            if key in _SCHEMA_STRIP_KEYS:
                continue
            if key == "properties" and isinstance(val, dict):
                cleaned["properties"] = {
                    prop_name: _resolve(prop_schema, seen_refs)
                    for prop_name, prop_schema in val.items()
                }
            elif key == "items":
                cleaned["items"] = _resolve(val, seen_refs)
            else:
                cleaned[key] = copy.deepcopy(val)

        if "required" in cleaned and "properties" in cleaned:
            cleaned["required"] = [
                r for r in cleaned["required"] if r in cleaned["properties"]
            ]
        return cleaned

    return _resolve(raw_schema, set())


def _is_retryable_gemini_error(exc: BaseException) -> bool:
    """Retry on rate limits (429 RESOURCE_EXHAUSTED), 503/5xx server errors, or transient network issues."""
    if isinstance(exc, genai_errors.ServerError):
        return True
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code in (429, 500, 502, 503, 504):
            return True
        if code == 400:
            return False
    msg = str(exc).upper()
    if any(tok in msg for tok in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "TIMED OUT", "TIMEOUT")):
        return True
    if isinstance(exc, (OSError, TimeoutError)):
        return True
    return False


def _is_503_unavailable_error(exc: Optional[BaseException]) -> bool:
    """Return True when Gemini returns 503 / UNAVAILABLE capacity errors."""
    if exc is None:
        return False
    code = getattr(exc, "code", None)
    if code == 503:
        return True
    msg = str(exc).upper()
    return "503" in msg or "UNAVAILABLE" in msg


def _gemini_retry_wait(retry_state: RetryCallState) -> float:
    """Compute retry wait seconds: patient backoff up to 90s on 503/UNAVAILABLE, up to 45s otherwise."""
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    attempt = max(1, retry_state.attempt_number)
    if _is_503_unavailable_error(exc):
        base = min(90.0, 8.0 * (2 ** (attempt - 1)))
        jitter = random.uniform(0.0, min(4.0, base * 0.1))
        return min(90.0, base + jitter)
    base = min(45.0, 4.0 * (2 ** (attempt - 1)))
    jitter = random.uniform(0.0, min(2.0, base * 0.1))
    return min(45.0, base + jitter)


def _log_gemini_retry(retry_state: RetryCallState) -> None:
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    wait_s = getattr(retry_state.next_action, "sleep", 0.0) if retry_state.next_action else 0.0
    print(
        f"[BRÚJULA] Error temporal Gemini ({type(exc).__name__}: {exc}); "
        f"reintentando en {wait_s:.1f}s (intento {retry_state.attempt_number}/8)...",
        flush=True,
    )


def _strip_json_fences(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


@retry(
    retry=retry_if_exception(_is_retryable_gemini_error),
    stop=stop_after_attempt(8),
    wait=_gemini_retry_wait,
    before_sleep=_log_gemini_retry,
    reraise=True,
)
def _call_gemini_structured(
    client: genai.Client,
    model_name: str,
    system_instruction: str,
    prompt: str,
    response_schema: Type[TModel],
    temperature: float = 0.65,
) -> TModel:
    """Invoke Gemini API with cleaned response_json_schema and validate via Pydantic model_validate_json."""
    json_schema = clean_json_schema_for_gemini(response_schema)
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_json_schema=json_schema,
            temperature=temperature,
        ),
    )

    text = _strip_json_fences(response.text or "")
    if not text:
        raise RuntimeError(f"Gemini devolvió una respuesta vacía para {response_schema.__name__}")
    return response_schema.model_validate_json(text)


def _ground_double_compass(
    sources_used: List[RawArticleItem],
    compass: Any,
) -> None:
    """Ensure DoubleCompass counts and source URLs match actual fetched RSS articles when available."""
    if not sources_used:
        return
    valid_urls = {s.url for s in sources_used}
    has_real = any(ref.url in valid_urls for ref in compass.sources)
    if not has_real:
        compass.sources = [
            ArticleSourceRef(
                name=s.source_name,
                url=s.url,
                political_bias=s.political_bias,
                geo_lens=s.geo_lens,
            )
            for s in sources_used[:6]
        ]
    bias_counts = Counter(ref.political_bias for ref in compass.sources)
    compass.political = PoliticalCounts(
        left_count=bias_counts.get("left", 0),
        center_count=bias_counts.get("center", 0),
        right_count=bias_counts.get("right", 0),
    )


def _attach_chapter_info(
    item: Any,
    assignment: ClusteredStoryAssignment,
    memory_map: Dict[str, Any],
) -> None:
    """Normalize chapter_info against persistent story_memory.json."""
    matched_id = (assignment.matched_storyline_id or "").strip()
    new_title = (assignment.storyline_title_if_new or "").strip()
    if matched_id and matched_id in memory_map:
        mem = memory_map[matched_id]
        item.chapter_info = ChapterInfo(
            storyline_id=mem.storyline_id,
            chapter_number=mem.chapter_count + 1,
            storyline_title=mem.title,
            recap_before=mem.recap_3_lines,
        )
    elif new_title:
        sid = matched_id or assignment.cluster_id
        if item.chapter_info is None:
            item.chapter_info = ChapterInfo(
                storyline_id=sid,
                chapter_number=1,
                storyline_title=new_title,
                recap_before="Inicio de cobertura en serie de este hilo estratégico.",
            )
        else:
            item.chapter_info.chapter_number = 1
            item.chapter_info.storyline_id = sid
    else:
        item.chapter_info = None


def count_edition_words(edition: Edition) -> int:
    """Compute realistic total readable word count across all 6 blocks."""
    parts: List[str] = []
    parts.extend(edition.executive_briefing)
    parts.append(edition.stat_of_the_day.label)
    parts.append(edition.stat_of_the_day.context)

    d = edition.dossier
    parts.extend([d.headline, d.subheadline, d.lead, d.pull_quote])
    for sec in d.sections:
        parts.extend([sec.subtitle, sec.body])
    for ev in d.timeline:
        parts.extend([ev.date, ev.event])
    for row in d.actors_table:
        parts.extend([row.actor, row.stance, row.wins_or_loses])
    parts.extend(d.what_to_watch)
    for g in d.glossary:
        parts.extend([g.term, g.definition])

    all_articles = (
        edition.sections.portada
        + edition.sections.mercados
        + edition.sections.radar_oculto
        + edition.sections.buenas_noticias
        + edition.sections.nota_bizarra
    )
    for art in all_articles:
        parts.extend([art.headline, art.subheadline, art.quick_summary, art.deep_analysis, art.pull_quote])
        parts.extend(art.facts_only)
        if art.real_world_impact:
            parts.append(art.real_world_impact)
        if art.smoke_detector:
            parts.extend([art.smoke_detector.sensational_headline, art.smoke_detector.reality_check])
        if art.diplomacy_translator:
            parts.extend([art.diplomacy_translator.official_quote, art.diplomacy_translator.plain_spanish])
        parts.extend([
            art.double_compass.geographic.west_angle,
            art.double_compass.geographic.non_west_angle,
            art.double_compass.perspectives.left_angle,
            art.double_compass.perspectives.center_angle,
            art.double_compass.perspectives.right_angle,
        ])
        parts.extend(art.what_to_watch)
        for g in art.glossary:
            parts.extend([g.term, g.definition])

    text = " ".join(parts)
    return len(re.findall(r"\S+", text))


def _clean_optional_text(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    stripped = val.strip()
    return stripped if stripped else None


def _normalize_article_fields(art: Article) -> None:
    art.real_world_impact = _clean_optional_text(art.real_world_impact)
    art.blindspot_label = _clean_optional_text(art.blindspot_label)


def generate_edition_with_gemini(
    raw_items: List[RawArticleItem],
    editorial_config: EditorialConfig,
    memory: StoryMemoryStore,
    edition_date: str,
    issue_number: int,
    api_key: str,
    model_override: Optional[str] = None,
    inter_step_delay_seconds: float = 3.5,
) -> Tuple[Edition, StoryMemoryStore]:
    """Execute the multi-step Gemini editorial pipeline and return Edition + updated StoryMemoryStore."""
    if not raw_items:
        raise RuntimeError("No hay artículos RSS recolectados para generar la edición.")

    model_name = model_override or editorial_config.gemini_model or "gemini-3.5-flash-lite"
    client = genai.Client(api_key=api_key)
    system_instruction = _tone_instructions(editorial_config)
    raw_by_index: Dict[int, RawArticleItem] = {item.index: item for item in raw_items}
    memory_map = get_storyline_map(memory)

    # ------------------------------------------------------------------
    # PASO 1: Mesa de Redacción — Curación y Clustering (13 a 16 temas)
    # ------------------------------------------------------------------
    print(f"[BRÚJULA] Paso 1/6 — Mesa de Redacción ({model_name})...")
    catalog_text = _catalog_for_curation(raw_items, max_items=240)
    memory_text = format_memory_for_prompt(memory)
    step1_prompt = (
        f"Fecha de edición: {edition_date} (Número #{issue_number}).\n\n"
        f"MEMORIA DE HILOS ACTIVOS (Capítulos previos):\n{memory_text}\n\n"
        f"CATÁLOGO DE NOTICIAS RECOLECTADAS (últimas 24-36h):\n{catalog_text}\n\n"
        f"TAREA — MESA DE REDACCIÓN:\n"
        f"Selecciona y agrupa entre 13 y 16 historias DISTINTAS (sin repetir el mismo tema entre bloques) "
        f"para construir una edición completa de ~5.500 palabras (~30-35 min de lectura) repartida en 6 bloques fijos:\n"
        f"1. dossier_assignment (exactamente 1 tema): El tema geopolítico o geo-económico de mayor calado estructural hoy.\n"
        f"2. portada_assignments (3 a 4 temas): Las noticias mundiales clave del día ('La Portada — Lo Gordo').\n"
        f"3. mercados_assignments (2 a 3 temas): Bancos centrales, energía, materias primas, bolsa, comercio global.\n"
        f"4. radar_oculto_assignments (exactamente 3 temas): Noticias estratégicas importantes poco cubiertas en Occidente y/o "
        f"Puntos Ciegos (Blindspots) cubiertos casi solo por un bando político o una región no occidental.\n"
        f"5. buenas_noticias_assignments (exactamente 2 temas): Avances reales y verificables en ciencia, energía, medicina o acuerdos internacionales. Cero cursilería.\n"
        f"6. nota_bizarra_assignments (1 a 2 temas): Historias reales, irónicas o surrealistas de política, diplomacia o economía mundial.\n\n"
        f"REGLAS ESTRICTAS:\n"
        f"- Reserva 2 a 3 huecos para temas del Radar Personal del usuario si hay noticias relevantes en el catálogo, marcando is_radar_personal=true.\n"
        f"- En cada assignment, incluye en source_indices TODOS los índices [n] del catálogo que cubran esa misma historia "
        f"(idealmente mezclando fuentes de distinta orientación política y lente geográfica).\n"
        f"- Marca include_smoke_detector=true en 3 o 4 noticias donde los titulares exageren o simplifiquen.\n"
        f"- Marca include_diplomacy_translator=true en 2 o 3 noticias con declaraciones oficiales o eufemismos.\n"
        f"- Si una noticia continúa un hilo de la memoria, pon su storyline_id exacto en matched_storyline_id.\n"
        f"- Los campos opcionales que no apliquen puedes omitirlos o dejarlos sin valor.\n"
    )
    curation = _call_gemini_structured(
        client, model_name, system_instruction, step1_prompt, NewsroomCurationPlan, temperature=0.45
    )

    if inter_step_delay_seconds > 0:
        time.sleep(inter_step_delay_seconds)

    # ------------------------------------------------------------------
    # PASO 2A: Redacción Profunda — El Dossier del Día (900-1.200 palabras)
    # ------------------------------------------------------------------
    print("[BRÚJULA] Paso 2/6 — Redactando El Dossier del Día...")
    dossier_ctx = _assignment_prompt_block(curation.dossier_assignment, raw_by_index, memory_map)
    step2a_prompt = (
        f"Edición {edition_date} — '{curation.edition_title}'.\n"
        f"BLOQUE 1: EL DOSSIER DEL DÍA (análisis insignia de 900 a 1.200 palabras totales).\n\n"
        f"{dossier_ctx}\n\n"
        f"INSTRUCCIONES DE EXTENSIÓN Y PROFUNDIDAD:\n"
        f"- `lead`: 120-160 palabras que enganchen con contexto histórico o paradoja económica.\n"
        f"- `sections`: 3 o 4 subcapítulos sustanciosos (220-300 palabras CADA UNO, separados por párrafos con \\n\\n). "
        f"Explica causas profundas, incentivos ocultos, historia previa y consecuencias a medio plazo.\n"
        f"- `timeline`: 4 a 6 hitos cronológicos concretos.\n"
        f"- `actors_table`: 4 a 6 actores clave con su postura real y quién gana / quién pierde.\n"
        f"- `what_to_watch`: 2 a 3 claves concretas sobre próximos pasos.\n"
        f"- `glossary`: 2 a 3 términos o siglas clave explicados con claridad.\n"
        f"- `double_compass`: Contraste real izquierda/centro/derecha + ángulo occidental vs no occidental, usando SOLO las fuentes asignadas.\n"
        f"- `storyline_update`: Resume en exactamente 3 líneas claras el estado actual de este hilo y añade 3-6 `keywords`.\n"
    )
    dossier_out = _call_gemini_structured(
        client, model_name, system_instruction, step2a_prompt, DossierGenerationOutput, temperature=0.65
    )

    if inter_step_delay_seconds > 0:
        time.sleep(inter_step_delay_seconds)

    # ------------------------------------------------------------------
    # PASO 2B: Portada + Briefing 60s + El Dato del Día
    # ------------------------------------------------------------------
    print("[BRÚJULA] Paso 3/6 — Redactando La Portada, Briefing y Dato del Día...")
    portada_ctx = "\n".join(
        _assignment_prompt_block(a, raw_by_index, memory_map) for a in curation.portada_assignments
    )
    step2b_prompt = (
        f"Edición {edition_date} — '{curation.edition_title}'.\n"
        f"BLOQUE 2: BRIEFING EJECUTIVO, EL DATO DEL DÍA Y LA PORTADA — LO GORDO.\n\n"
        f"Dossier de hoy (ya cubierto aparte, NO lo repitas en el briefing salvo 1 mención): {dossier_out.dossier.headline}\n\n"
        f"HISTORIAS ASIGNADAS PARA PORTADA:\n{portada_ctx}\n\n"
        f"INSTRUCCIONES:\n"
        f"- `executive_briefing`: Exactamente 5 bullets ultracortos (1 frase afilada por bullet) para enterarse de todo el día en 60 segundos.\n"
        f"- `stat_of_the_day`: 1 dato macroeconómico o geopolítico potente ligado a las noticias de hoy, con 4 a 6 puntos numéricos reales o comparables para gráfico SVG (`bar` o `line`).\n"
        f"- `articles`: Exactamente {len(curation.portada_assignments)} artículos con section='portada'.\n"
        f"- Cada artículo debe tener `deep_analysis` de 350 a 450 palabras (3-4 párrafos separados con \\n\\n), "
        f"`facts_only` (3-4 hechos limpios), `quick_summary` (2-3 frases), `pull_quote`, `double_compass`, `what_to_watch` (2-3 puntos) y `glossary` (1-3 términos).\n"
        f"- Incluye `smoke_detector` o `diplomacy_translator` SOLO en los artículos donde se solicitó arriba; en los demás, omite esos campos.\n"
    )
    portada_out = _call_gemini_structured(
        client, model_name, system_instruction, step2b_prompt, PortadaAndBriefingOutput, temperature=0.65
    )

    if inter_step_delay_seconds > 0:
        time.sleep(inter_step_delay_seconds)

    # ------------------------------------------------------------------
    # PASO 2C: Mercados y Pasta
    # ------------------------------------------------------------------
    print("[BRÚJULA] Paso 4/6 — Redactando Mercados y Pasta...")
    mercados_ctx = "\n".join(
        _assignment_prompt_block(a, raw_by_index, memory_map) for a in curation.mercados_assignments
    )
    step2c_prompt = (
        f"Edición {edition_date} — BLOQUE 3: MERCADOS Y PASTA.\n\n"
        f"HISTORIAS ASIGNADAS:\n{mercados_ctx}\n\n"
        f"INSTRUCCIONES:\n"
        f"- Redacta exactamente {len(curation.mercados_assignments)} artículos con section='mercados'.\n"
        f"- Extensión de `deep_analysis`: 300 a 400 palabras por artículo (3 párrafos con \\n\\n), explicando mecanismos financieros, tipos de interés, cadenas de suministro o materias primas con claridad estilo VisualEconomik.\n"
        f"- Incluye `facts_only` (3-4 hechos), `what_to_watch` (2-3 puntos) y `glossary` (1-3 términos) en cada artículo.\n"
        f"- OBLIGATORIO en todos: `real_world_impact` ('¿Y esto cómo se nota en el mundo real?': hipotecas, cesta de la compra, factura eléctrica, empleo o ahorro).\n"
        f"- Incluye `smoke_detector` o `diplomacy_translator` SOLO donde se indicó; en el resto omítelos.\n"
    )
    mercados_out = _call_gemini_structured(
        client, model_name, system_instruction, step2c_prompt, MercadosGenerationOutput, temperature=0.6
    )

    if inter_step_delay_seconds > 0:
        time.sleep(inter_step_delay_seconds)

    # ------------------------------------------------------------------
    # PASO 2D: El Radar Oculto y Puntos Ciegos
    # ------------------------------------------------------------------
    print("[BRÚJULA] Paso 5/6 — Redactando El Radar Oculto y Puntos Ciegos...")
    radar_ctx = "\n".join(
        _assignment_prompt_block(a, raw_by_index, memory_map) for a in curation.radar_oculto_assignments
    )
    step2d_prompt = (
        f"Edición {edition_date} — BLOQUE 4: EL RADAR OCULTO Y PUNTOS CIEGOS.\n\n"
        f"HISTORIAS ASIGNADAS:\n{radar_ctx}\n\n"
        f"INSTRUCCIONES:\n"
        f"- Redacta exactamente {len(curation.radar_oculto_assignments)} artículos con section='radar_oculto'.\n"
        f"- Extensión de `deep_analysis`: 280 a 380 palabras por artículo (3 párrafos con \\n\\n), más `facts_only` (2-4), `what_to_watch` (2-3) y `glossary` (1-3).\n"
        f"- Explica explícitamente POR QUÉ los medios occidentales o un espectro político lo están ignorando o infravalorando, y rellena `blindspot_label` (ej: 'Punto Ciego Occidente', 'Punto Ciego Izquierda', 'Punto Ciego Derecha', 'Cobertura Regional').\n"
    )
    radar_out = _call_gemini_structured(
        client, model_name, system_instruction, step2d_prompt, RadarOcultoGenerationOutput, temperature=0.65
    )

    if inter_step_delay_seconds > 0:
        time.sleep(inter_step_delay_seconds)

    # ------------------------------------------------------------------
    # PASO 2E: Buenas Noticias — Sin Humo + La Nota Bizarra
    # ------------------------------------------------------------------
    print("[BRÚJULA] Paso 6/6 — Redactando Buenas Noticias y La Nota Bizarra...")
    buenas_ctx = "\n".join(
        _assignment_prompt_block(a, raw_by_index, memory_map) for a in curation.buenas_noticias_assignments
    )
    bizarra_ctx = "\n".join(
        _assignment_prompt_block(a, raw_by_index, memory_map) for a in curation.nota_bizarra_assignments
    )
    step2e_prompt = (
        f"Edición {edition_date} — BLOQUES 5 Y 6: BUENAS NOTICIAS (SIN HUMO) Y LA NOTA BIZARRA.\n\n"
        f"HISTORIAS PARA BUENAS NOTICIAS (section='buenas_noticias'):\n{buenas_ctx}\n\n"
        f"HISTORIAS PARA LA NOTA BIZARRA (section='nota_bizarra'):\n{bizarra_ctx}\n\n"
        f"INSTRUCCIONES:\n"
        f"- `buenas_noticias`: Exactamente {len(curation.buenas_noticias_assignments)} artículos (250-320 palabras de análisis cada uno). Avances verificables en ciencia, energía, medicina, tecnología o diplomacia constructiva, explicando limitaciones reales sin autobombo.\n"
        f"- `nota_bizarra`: Exactamente {len(curation.nota_bizarra_assignments)} artículos (200-280 palabras de análisis cada uno). Historias reales, insólitas o deliciosamente irónicas de la política o economía mundial para cerrar la lectura con una sonrisa inteligente.\n"
        f"- Incluye `facts_only` (2-4), `what_to_watch` (2) y `glossary` (1-2) en cada artículo.\n"
    )
    buenas_bizarra_out = _call_gemini_structured(
        client, model_name, system_instruction, step2e_prompt, BuenasYBizarraGenerationOutput, temperature=0.75
    )

    # ------------------------------------------------------------------
    # PASO 3: Post-procesado, verificación determinista y ensamblaje final
    # ------------------------------------------------------------------
    dossier: Dossier = dossier_out.dossier
    dossier.id = "dossier-del-dia"
    dossier_sources = [raw_by_index[i] for i in curation.dossier_assignment.source_indices if i in raw_by_index]
    _ground_double_compass(dossier_sources, dossier.double_compass)
    _attach_chapter_info(dossier, curation.dossier_assignment, memory_map)
    dossier.is_radar_personal = dossier.is_radar_personal or curation.dossier_assignment.is_radar_personal

    def _normalize_articles(
        articles: List[Article],
        assignments: List[ClusteredStoryAssignment],
        section_name: SectionName,
    ) -> List[Article]:
        normalized: List[Article] = []
        for idx, art in enumerate(articles):
            art.section = section_name
            _normalize_article_fields(art)
            assign = assignments[idx] if idx < len(assignments) else assignments[-1]
            sources = [raw_by_index[i] for i in assign.source_indices if i in raw_by_index]
            _ground_double_compass(sources, art.double_compass)
            _attach_chapter_info(art, assign, memory_map)
            art.is_radar_personal = art.is_radar_personal or assign.is_radar_personal
            if section_name == "mercados" and (not art.real_world_impact or not art.real_world_impact.strip()):
                art.real_world_impact = art.quick_summary
            normalized.append(art)
        return normalized

    portada_articles = _normalize_articles(portada_out.articles, curation.portada_assignments, "portada")
    mercados_articles = _normalize_articles(mercados_out.articles, curation.mercados_assignments, "mercados")
    radar_articles = _normalize_articles(radar_out.articles, curation.radar_oculto_assignments, "radar_oculto")
    buenas_articles = _normalize_articles(buenas_bizarra_out.buenas_noticias, curation.buenas_noticias_assignments, "buenas_noticias")
    bizarra_articles = _normalize_articles(buenas_bizarra_out.nota_bizarra, curation.nota_bizarra_assignments, "nota_bizarra")

    edition = Edition(
        meta=EditionMeta(
            edition_date=edition_date,
            issue_number=issue_number,
            edition_title=curation.edition_title,
            total_word_count=1,
            reading_time_quick_min=6,
            reading_time_deep_min=30,
        ),
        executive_briefing=portada_out.executive_briefing,
        stat_of_the_day=portada_out.stat_of_the_day,
        dossier=dossier,
        sections=EditionSections(
            portada=portada_articles,
            mercados=mercados_articles,
            radar_oculto=radar_articles,
            buenas_noticias=buenas_articles,
            nota_bizarra=bizarra_articles,
        ),
    )

    total_words = count_edition_words(edition)
    quick_words = len(" ".join(edition.executive_briefing).split()) + sum(
        len(a.quick_summary.split())
        for a in (portada_articles + mercados_articles + radar_articles + buenas_articles + bizarra_articles)
    )
    edition.meta.total_word_count = total_words
    edition.meta.reading_time_quick_min = max(4, round(quick_words / 185))
    edition.meta.reading_time_deep_min = max(20, round(total_words / 185))

    # Update persistent storyline memory
    all_updates: List[StoryRecapUpdate] = [dossier_out.storyline_update]
    all_updates.extend(portada_out.storyline_updates)
    all_updates.extend(mercados_out.storyline_updates)
    all_updates.extend(radar_out.storyline_updates)
    updated_memory = apply_storyline_updates(memory, all_updates, edition_date)

    return edition, updated_memory
