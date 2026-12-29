from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from backend.editorial import generate_edition_with_gemini
from backend.fetcher import fetch_all_sources, load_sources
from backend.generate_epub import build_epub
from backend.memory import load_story_memory, save_story_memory
from backend.mock_edition import build_mock_edition
from backend.models import ArchiveIndex, ArchiveIndexEntry, Edition, EditorialConfig


MAX_ARCHIVE_DAYS = 7


def load_editorial_config(path: Path) -> EditorialConfig:
    """Load editorial preferences from config/editorial_config.json."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return EditorialConfig.model_validate(raw)


def _compute_next_issue_number(index_path: Path, edition_date: str) -> int:
    """Autoincrement issue_number based on public/data/index.json, avoiding bump on same-day rerun."""
    if not index_path.exists():
        return 1
    try:
        idx = ArchiveIndex.model_validate_json(index_path.read_text(encoding="utf-8"))
    except Exception:
        return 1
    if not idx.editions:
        return 1
    for entry in idx.editions:
        if entry.edition_date == edition_date:
            return entry.issue_number
    return max(e.issue_number for e in idx.editions) + 1


def _write_edition_outputs(edition: Edition, output_data_dir: Path, skip_epub: bool = False) -> None:
    """Persist latest.json, archive/YYYY-MM-DD.json (pruned to 7 days), index.json, and brujula_hoy.epub."""
    output_data_dir.mkdir(parents=True, exist_ok=True)
    archive_dir = output_data_dir / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)

    payload_text = json.dumps(edition.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
    latest_path = output_data_dir / "latest.json"
    archive_file = archive_dir / f"{edition.meta.edition_date}.json"

    latest_path.write_text(payload_text, encoding="utf-8")
    archive_file.write_text(payload_text, encoding="utf-8")

    # Prune archive to the newest MAX_ARCHIVE_DAYS (7 days)
    archive_files = sorted(archive_dir.glob("*.json"), key=lambda p: p.name, reverse=True)
    for stale in archive_files[MAX_ARCHIVE_DAYS:]:
        stale.unlink(missing_ok=True)

    kept_files = sorted(archive_dir.glob("*.json"), key=lambda p: p.name, reverse=True)
    index_entries: List[ArchiveIndexEntry] = []
    for path in kept_files:
        try:
            ed = Edition.model_validate_json(path.read_text(encoding="utf-8"))
            index_entries.append(
                ArchiveIndexEntry(
                    edition_date=ed.meta.edition_date,
                    issue_number=ed.meta.issue_number,
                    edition_title=ed.meta.edition_title,
                    total_word_count=ed.meta.total_word_count,
                    reading_time_quick_min=ed.meta.reading_time_quick_min,
                    reading_time_deep_min=ed.meta.reading_time_deep_min,
                    path=f"data/archive/{path.name}",
                )
            )
        except Exception:
            continue

    index_obj = ArchiveIndex(
        latest_date=edition.meta.edition_date,
        editions=index_entries,
    )
    (output_data_dir / "index.json").write_text(
        json.dumps(index_obj.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if not skip_epub:
        epub_path = output_data_dir / "brujula_hoy.epub"
        build_epub(edition, epub_path)


def run_pipeline(
    root_dir: Path,
    mock: bool = False,
    edition_date: Optional[str] = None,
    model_override: Optional[str] = None,
    skip_epub: bool = False,
) -> Edition:
    """Run the full daily newspaper generation pipeline (mock or live Gemini API)."""
    config_dir = root_dir / "config"
    data_dir = root_dir / "public" / "data"

    date_str = edition_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    index_path = data_dir / "index.json"
    memory_path = data_dir / "story_memory.json"

    issue_number = _compute_next_issue_number(index_path, date_str)
    editorial_config = load_editorial_config(config_dir / "editorial_config.json")
    memory = load_story_memory(memory_path)

    if mock:
        print(f"[BRÚJULA] Generando edición MOCK #{issue_number:03d} ({date_str})...")
        edition, updated_memory = build_mock_edition(date_str, issue_number, memory)
    else:
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "Falta la variable de entorno GEMINI_API_KEY. Usa --mock para generar sin API."
            )
        sources = load_sources(config_dir / "sources.json")
        print(f"[BRÚJULA] Recolectando {len(sources)} fuentes RSS...")
        raw_items, warnings = fetch_all_sources(sources, window_hours=36, timeout_seconds=8)
        for w in warnings:
            print(" ", w)
        print(f"[BRÚJULA] {len(raw_items)} noticias válidas tras filtrar ruido.")

        edition, updated_memory = generate_edition_with_gemini(
            raw_items=raw_items,
            editorial_config=editorial_config,
            memory=memory,
            edition_date=date_str,
            issue_number=issue_number,
            api_key=api_key,
            model_override=model_override,
        )

    save_story_memory(updated_memory, memory_path)
    _write_edition_outputs(edition, data_dir, skip_epub=skip_epub)
    print(
        f"[BRÚJULA] Edición #{edition.meta.issue_number:03d} completada: "
        f"{edition.meta.total_word_count} palabras · "
        f"{edition.meta.reading_time_deep_min} min (Café) / "
        f"{edition.meta.reading_time_quick_min} min (Prisa)."
    )
    return edition


def main() -> int:
    parser = argparse.ArgumentParser(description="Generador diario de BRÚJULA para Kindle y EPUB.")
    parser.add_argument("--mock", action="store_true", help="Generar edición realista de prueba sin API.")
    parser.add_argument("--date", default=None, help="Fecha de edición YYYY-MM-DD (por defecto UTC hoy).")
    parser.add_argument("--model", default=None, help="Modelo Gemini a usar (ej. gemini-2.5-flash).")
    parser.add_argument("--skip-epub", action="store_true", help="Omitir generación de brujula_hoy.epub.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Raíz del repositorio.",
    )
    args = parser.parse_args()

    try:
        run_pipeline(
            root_dir=args.root,
            mock=args.mock,
            edition_date=args.date,
            model_override=args.model,
            skip_epub=args.skip_epub,
        )
    except Exception as exc:
        print(f"[ERROR BRÚJULA] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
