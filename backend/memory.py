from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from backend.models import StorylineMemoryItem, StoryMemoryStore, StoryRecapUpdate


MAX_ACTIVE_STORYLINES = 25


def load_story_memory(memory_path: Path) -> StoryMemoryStore:
    """Load persistent storyline memory from public/data/story_memory.json."""
    if not memory_path.exists():
        return StoryMemoryStore(stories=[])
    raw = json.loads(memory_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return StoryMemoryStore(stories=[StorylineMemoryItem.model_validate(x) for x in raw])
    return StoryMemoryStore.model_validate(raw)


def save_story_memory(memory: StoryMemoryStore, memory_path: Path) -> None:
    """Persist up to MAX_ACTIVE_STORYLINES active geopolitical storylines."""
    memory_path.parent.mkdir(parents=True, exist_ok=True)
    sorted_stories = sorted(
        memory.stories,
        key=lambda s: (s.last_updated, s.chapter_count),
        reverse=True,
    )[:MAX_ACTIVE_STORYLINES]
    payload = StoryMemoryStore(stories=sorted_stories).model_dump(mode="json")
    memory_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def format_memory_for_prompt(memory: StoryMemoryStore) -> str:
    """Render existing active storylines as concise prompt context for Step 1."""
    if not memory.stories:
        return "(Sin hilos previos registrados todavía; crea nuevos storyline_id descriptivos en kebab-case para los grandes temas abiertos.)"
    lines: List[str] = []
    for item in memory.stories:
        kw = ", ".join(item.keywords[:6])
        lines.append(
            f"- ID: {item.storyline_id} | Título: {item.title} | Capítulos: {item.chapter_count} | "
            f"Último: {item.last_updated} | Palabras clave: [{kw}]\n"
            f"  Resumen 3 líneas: {item.recap_3_lines}"
        )
    return "\n".join(lines)


def get_storyline_map(memory: StoryMemoryStore) -> Dict[str, StorylineMemoryItem]:
    """Return a lookup dictionary keyed by storyline_id."""
    return {item.storyline_id: item for item in memory.stories}


def apply_storyline_updates(
    memory: StoryMemoryStore,
    updates: List[StoryRecapUpdate],
    edition_date: str,
) -> StoryMemoryStore:
    """Increment chapter counts for continued storylines and register newly opened ones."""
    by_id: Dict[str, StorylineMemoryItem] = {s.storyline_id: s for s in memory.stories}
    seen_today = set()

    for upd in updates:
        sid = upd.storyline_id.strip()
        if not sid or sid in seen_today:
            continue
        seen_today.add(sid)

        existing: Optional[StorylineMemoryItem] = by_id.get(sid)
        if existing is not None:
            # Avoid double-incrementing if re-running the same edition_date
            next_count = (
                existing.chapter_count
                if existing.last_updated == edition_date
                else existing.chapter_count + 1
            )
            by_id[sid] = StorylineMemoryItem(
                storyline_id=sid,
                title=upd.title.strip() or existing.title,
                chapter_count=next_count,
                last_updated=edition_date,
                recap_3_lines=upd.recap_3_lines.strip(),
                keywords=upd.keywords[:8] or existing.keywords,
            )
        else:
            by_id[sid] = StorylineMemoryItem(
                storyline_id=sid,
                title=upd.title.strip(),
                chapter_count=1,
                last_updated=edition_date,
                recap_3_lines=upd.recap_3_lines.strip(),
                keywords=upd.keywords[:8],
            )

    merged = sorted(
        by_id.values(),
        key=lambda s: (s.last_updated, s.chapter_count),
        reverse=True,
    )[:MAX_ACTIVE_STORYLINES]
    return StoryMemoryStore(stories=merged)
