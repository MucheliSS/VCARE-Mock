from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vcare_app.config import load_config
from vcare_app.repositories import PostgresRepository
from vcare_app.seed import build_seed_state
from vcare_app.adapters.embeddings import HashEmbeddingAdapter


def main() -> None:
    config = load_config()
    if not config.use_postgres:
        print("Postgres mode is not configured. Nothing to bootstrap.")
        return
    schema_sql = (ROOT / "db" / "schema.sql").read_text(encoding="utf-8")
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError("psycopg is required for database bootstrap.") from exc

    with psycopg.connect(config.database_url or "") as connection, connection.cursor() as cursor:
        cursor.execute(schema_sql)
        connection.commit()

    seed_state = build_seed_state(
        repository_mode=config.repository_mode,
        prompt_version=config.prompt_version,
        evaluator_model_id=config.evaluator_model_id,
        writer_model_id=config.writer_model_id,
        app_version=config.app_version,
        app_root=ROOT,
        embedding_adapter=HashEmbeddingAdapter(),
    )
    PostgresRepository(config.database_url or "", seed_state)
    print("Postgres bootstrap completed.")


if __name__ == "__main__":
    main()

