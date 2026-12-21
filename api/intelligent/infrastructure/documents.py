from __future__ import annotations

from shared.database.postgres import fetch_rows


def search_documents(dsn: str, tenant_id: str, embedding: list[float] | None, limit: int) -> list[dict]:
    if not dsn:
        return []
    bounded = max(1, min(int(limit), 20))
    if embedding:
        vector = "[" + ",".join(str(float(value)) for value in embedding) + "]"
        rows = fetch_rows(
            dsn,
            """
            SELECT document_id, 1 - (embedding <=> %s::vector) AS score
            FROM mart.document_embedding
            WHERE tenant_id = %s AND embedding IS NOT NULL
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (vector, tenant_id, vector, bounded),
        )
    else:
        rows = fetch_rows(
            dsn,
            """
            SELECT document_id, NULL::float AS score
            FROM mart.document_embedding
            WHERE tenant_id = %s
            ORDER BY document_id
            LIMIT %s
            """,
            (tenant_id, bounded),
        )
    return [{"documentId": row["document_id"], "score": row["score"]} for row in rows]
