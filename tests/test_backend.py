from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from google.genai import errors as genai_errors

from tenacity import RetryCallState, Future

from backend.editorial import (
    _SCHEMA_STRIP_KEYS,
    _call_gemini_structured,
    _gemini_retry_wait,
    _is_503_unavailable_error,
    _is_retryable_gemini_error,
    clean_json_schema_for_gemini,
)
from backend.fetcher import _clean_html, _is_noise, load_sources
from backend.main import _compute_next_issue_number, load_editorial_config, run_pipeline
from backend.memory import apply_storyline_updates, load_story_memory
from backend.models import (
    BuenasYBizarraGenerationOutput,
    DossierGenerationOutput,
    Edition,
    MercadosGenerationOutput,
    NewsroomCurationPlan,
    PortadaAndBriefingOutput,
    RadarOcultoGenerationOutput,
    StoryMemoryStore,
    StoryRecapUpdate,
)
from backend.update_preferences import update_topic_weight


ROOT = Path(__file__).resolve().parent.parent


def test_sources_config_diversity_and_count() -> None:
    sources = load_sources(ROOT / "config" / "sources.json")
    assert 30 <= len(sources) <= 35

    biases = {s.political_bias for s in sources}
    lenses = {s.geo_lens for s in sources}
    categories = {s.category_hint for s in sources}

    assert biases == {"left", "center", "right"}
    assert {"west", "asia", "middle_east", "global_south", "economics"}.issubset(lenses)
    assert categories == {"geopolitics", "markets", "science_good_news", "weird_world"}


def test_noise_filter_and_html_cleaning() -> None:
    assert _is_noise("Best Amazon Deals for Black Friday", "Save big today") is True
    assert _is_noise("ASML EUV lithography controls tighten", "Supply chain shift") is False
    cleaned = _clean_html("<p>Hola <b>mundo</b> &amp; economía</p>", max_chars=50)
    assert cleaned == "Hola mundo & economía"


def test_story_memory_update_and_cap() -> None:
    mem = StoryMemoryStore(stories=[])
    updates = [
        StoryRecapUpdate(
            storyline_id=f"thread-{i}",
            title=f"Hilo {i}",
            recap_3_lines="Resumen en tres líneas.",
            keywords=["geo", "econ"],
        )
        for i in range(30)
    ]
    updated = apply_storyline_updates(mem, updates, "2026-12-29")
    assert len(updated.stories) == 25

    # Advancing the next day increments existing storyline chapter_count
    next_day = apply_storyline_updates(
        updated,
        [
            StoryRecapUpdate(
                storyline_id=updated.stories[0].storyline_id,
                title=updated.stories[0].title,
                recap_3_lines="Actualización capítulo 2.",
                keywords=["geo", "econ"],
            )
        ],
        "2026-12-30",
    )
    match = next(s for s in next_day.stories if s.storyline_id == updated.stories[0].storyline_id)
    assert match.chapter_count == 2


def test_mock_pipeline_end_to_end(tmp_path: Path) -> None:
    # Copy config into isolated temp workspace
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "sources.json").write_text(
        (ROOT / "config" / "sources.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (tmp_path / "config" / "editorial_config.json").write_text(
        (ROOT / "config" / "editorial_config.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    edition = run_pipeline(tmp_path, mock=True, edition_date="2026-12-29")
    assert isinstance(edition, Edition)
    assert 5000 <= edition.meta.total_word_count <= 6500
    assert 27 <= edition.meta.reading_time_deep_min <= 38
    assert len(edition.executive_briefing) == 5
    assert len(edition.dossier.sections) >= 3
    assert len(edition.sections.portada) >= 3
    assert len(edition.sections.mercados) >= 2
    assert len(edition.sections.radar_oculto) == 3
    assert len(edition.sections.buenas_noticias) == 2
    assert len(edition.sections.nota_bizarra) >= 1
    for art in edition.sections.mercados:
        assert art.real_world_impact

    data_dir = tmp_path / "public" / "data"
    assert (data_dir / "latest.json").exists()
    assert (data_dir / "index.json").exists()
    assert (data_dir / "story_memory.json").exists()
    assert (data_dir / "archive" / "2026-12-29.json").exists()
    epub_path = data_dir / "brujula_hoy.epub"
    assert epub_path.exists()
    assert zipfile.is_zipfile(epub_path)

    # Running 8 more days verifies 7-day archive retention and autoincremental issue_number
    for day in range(2, 10):
        run_pipeline(tmp_path, mock=True, edition_date=f"2027-01-0{day}", skip_epub=True)
    archived = list((data_dir / "archive").glob("*.json"))
    assert len(archived) == 7
    index_raw = json.loads((data_dir / "index.json").read_text(encoding="utf-8"))
    assert index_raw["editions"][0]["issue_number"] == 9


def test_update_preferences_clamps_weights(tmp_path: Path) -> None:
    cfg_path = tmp_path / "editorial_config.json"
    cfg_path.write_text(
        (ROOT / "config" / "editorial_config.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    cfg = update_topic_weight(cfg_path, "semiconductores", 1)
    assert cfg.preferred_topics_weights["semiconductores"] == 2
    cfg = update_topic_weight(cfg_path, "nuevo_tema", -1)
    assert cfg.preferred_topics_weights["nuevo_tema"] == -1


def test_editorial_config_keeps_gemini_35_flash_lite() -> None:
    cfg = load_editorial_config(ROOT / "config" / "editorial_config.json")
    assert cfg.gemini_model == "gemini-3.5-flash-lite"


def test_clean_json_schema_for_gemini_strips_state_explosions() -> None:
    def _assert_clean(node: object, in_props: bool = False) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if not in_props:
                    assert k not in _SCHEMA_STRIP_KEYS
                    assert k != "$ref"
                    assert k != "anyOf"
                _assert_clean(v, in_props=(k == "properties"))
        elif isinstance(node, list):
            for item in node:
                _assert_clean(item, in_props=False)

    for model_cls in (
        NewsroomCurationPlan,
        DossierGenerationOutput,
        PortadaAndBriefingOutput,
        MercadosGenerationOutput,
        RadarOcultoGenerationOutput,
        BuenasYBizarraGenerationOutput,
    ):
        cleaned = clean_json_schema_for_gemini(model_cls)
        _assert_clean(cleaned)


def test_relaxed_validation_accepts_fewer_articles_and_missing_optional_fields() -> None:
    # Simulate Radar Oculto returning 2 articles instead of 3 and omitting optional fields
    raw_json = json.dumps(
        {
            "articles": [
                {
                    "id": f"radar-{i}",
                    "section": "radar_oculto",
                    "kicker": "RADAR",
                    "region": "Asia",
                    "headline": f"Titular {i}",
                    "subheadline": "Bajada breve",
                    "quick_summary": "Resumen breve.",
                    "facts_only": ["Hecho 1"],
                    "deep_analysis": "Análisis de prueba.",
                    "pull_quote": "Cita clave.",
                    "double_compass": {
                        "political": {"left_count": 1, "center_count": 1, "right_count": 0},
                        "geographic": {
                            "west_angle": "Enfoque oeste",
                            "non_west_angle": "Enfoque regional",
                            "lenses_present": ["asia"],
                        },
                        "perspectives": {
                            "left_angle": "Izq",
                            "center_angle": "Centro",
                            "right_angle": "Der",
                        },
                        "sources": [],
                    },
                    "what_to_watch": ["Clave 1"],
                    "glossary": [{"term": "GNL", "definition": "Gas natural licuado"}],
                }
                for i in range(2)
            ]
        }
    )
    parsed = RadarOcultoGenerationOutput.model_validate_json(raw_json)
    assert len(parsed.articles) == 2

    # Simulate Mercados missing real_world_impact -> auto-filled with quick_summary
    mercados_json = json.dumps(
        {
            "articles": [
                {
                    "id": "mer-1",
                    "section": "mercados",
                    "kicker": "MERCADOS",
                    "region": "Europa",
                    "headline": "Tipos BCE",
                    "subheadline": "Bajada",
                    "quick_summary": "Alivio en hipotecas variables.",
                    "facts_only": ["Dato BCE"],
                    "deep_analysis": "Texto.",
                    "pull_quote": "Cita.",
                    "double_compass": {
                        "political": {"left_count": 0, "center_count": 1, "right_count": 0},
                        "geographic": {
                            "west_angle": "Oeste",
                            "non_west_angle": "Regional",
                            "lenses_present": ["economics"],
                        },
                        "perspectives": {
                            "left_angle": "Izq",
                            "center_angle": "Centro",
                            "right_angle": "Der",
                        },
                    },
                    "what_to_watch": ["Próxima reunión"],
                    "glossary": [{"term": "BCE", "definition": "Banco Central Europeo"}],
                }
            ]
        }
    )
    mercados = MercadosGenerationOutput.model_validate_json(mercados_json)
    assert mercados.articles[0].real_world_impact == "Alivio en hipotecas variables."


def test_retryable_gemini_errors() -> None:
    err_429 = genai_errors.ClientError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}}, None)
    err_503 = genai_errors.ServerError(503, {"error": {"message": "UNAVAILABLE"}}, None)
    err_400 = genai_errors.ClientError(400, {"error": {"message": "INVALID_ARGUMENT"}}, None)
    assert _is_retryable_gemini_error(err_429) is True
    assert _is_retryable_gemini_error(err_503) is True
    assert _is_retryable_gemini_error(err_400) is False
    assert _is_retryable_gemini_error(RuntimeError("429 RESOURCE_EXHAUSTED")) is True
    assert _is_retryable_gemini_error(RuntimeError("503 Service Unavailable")) is True
    assert _is_retryable_gemini_error(ValueError("bad input")) is False


def test_503_patient_retry_backoff_up_to_90s() -> None:
    err_503 = genai_errors.ServerError(503, {"error": {"message": "UNAVAILABLE"}}, None)
    assert _is_503_unavailable_error(err_503) is True
    assert _call_gemini_structured.retry.stop.max_attempt_number == 8

    waits = []
    for attempt in range(1, 8):
        fut = Future(attempt)
        fut.set_exception(err_503)
        rs = RetryCallState(retry_object=_call_gemini_structured.retry, fn=None, args=(), kwargs={})
        rs.attempt_number = attempt
        rs.outcome = fut
        w = _gemini_retry_wait(rs)
        assert 8.0 <= w <= 90.0
        waits.append(w)

    # Later attempts cap at 90s while progressing patiently beyond 45s
    assert waits[0] < 15.0
    assert waits[3] >= 64.0
    assert waits[-1] <= 90.0
