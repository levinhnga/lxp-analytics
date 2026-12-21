from __future__ import annotations


def main() -> int:
    from shared.config.settings import Settings

    settings = Settings.load()
    if not settings.postgres_dsn:
        print("POSTGRES_DSN is not set. No embeddings were written.")
        return 0
    import psycopg

    with psycopg.connect(settings.postgres_dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM mart.document_embedding")
            count = cursor.fetchone()[0]
    if count == 0:
        print("No documents are indexed. Document search stays empty.")
        return 0
    print(f"{count} document embeddings are already stored.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
