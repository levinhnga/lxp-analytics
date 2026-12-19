from __future__ import annotations


class MemoryWebhookStore:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, hook: dict) -> None:
        self.rows.append(hook)

    def list(self, tenant_id: str) -> list[dict]:
        return [row for row in self.rows if row["tenantId"].lower() == tenant_id.lower()]

    def delete(self, tenant_id: str, hook_id: str) -> None:
        self.rows = [
            row
            for row in self.rows
            if not (row["id"] == hook_id and row["tenantId"].lower() == tenant_id.lower())
        ]


class PostgresWebhookStore:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def add(self, hook: dict) -> None:
        import psycopg

        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "INSERT INTO app.webhooks (id, tenant_id, url, events) VALUES (%s, %s, %s, %s)",
                (hook["id"], hook["tenantId"], hook["url"], hook["events"]),
            )

    def list(self, tenant_id: str) -> list[dict]:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id::text AS id, tenant_id::text AS tenant_id, url, events FROM app.webhooks WHERE tenant_id = %s",
                    (tenant_id,),
                )
                return [
                    {
                        "id": row["id"],
                        "tenantId": row["tenant_id"],
                        "url": row["url"],
                        "events": list(row["events"]),
                    }
                    for row in cursor.fetchall()
                ]

    def delete(self, tenant_id: str, hook_id: str) -> None:
        import psycopg

        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                "DELETE FROM app.webhooks WHERE id = %s AND tenant_id = %s",
                (hook_id, tenant_id),
            )
