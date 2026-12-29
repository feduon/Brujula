from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from backend.models import EditorialConfig


def update_topic_weight(config_path: Path, topic: str, delta: int) -> EditorialConfig:
    """Adjust preferred_topics_weights in editorial_config.json clamped to [-2, +2]."""
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    cfg = EditorialConfig.model_validate(raw)

    clean_topic = topic.strip().lower().replace(" ", "_")
    if not clean_topic:
        raise ValueError("El tema no puede estar vacío.")

    current = cfg.preferred_topics_weights.get(clean_topic, 0)
    updated = max(-2, min(2, current + delta))
    cfg.preferred_topics_weights[clean_topic] = updated

    config_path.write_text(
        json.dumps(cfg.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return cfg


def main() -> int:
    parser = argparse.ArgumentParser(description="Actualiza pesos editoriales desde feedback del Kindle.")
    parser.add_argument("--config", type=Path, default=Path("config/editorial_config.json"))
    parser.add_argument("--topic", required=True, help="Tema o tag principal del artículo")
    parser.add_argument("--vote", choices=["up", "down"], required=True)
    args = parser.parse_args()

    delta = 1 if args.vote == "up" else -1
    cfg = update_topic_weight(args.config, args.topic, delta)
    print(f"Peso actualizado para '{args.topic}': {cfg.preferred_topics_weights}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
