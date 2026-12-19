from __future__ import annotations

DASHBOARDS = (
    {
        "name": "Users by country",
        "prefix": "learners_by_country__",
        "sql": "SELECT region, country, user_count FROM metabase.{view} ORDER BY user_count DESC",
    },
    {
        "name": "Prompt usage",
        "prefix": "prompt_usage__",
        "sql": "SELECT prompt_section_id, request_count FROM metabase.{view} ORDER BY request_count DESC",
    },
    {
        "name": "Campaign deliveries",
        "prefix": "campaign_deliveries__",
        "sql": "SELECT delivery_id, status, sent_at, opened_at, clicked_at FROM metabase.{view}",
    },
)


def card_query(database_id: int, name: str, statement: str) -> dict:
    return {
        "name": name,
        "dataset_query": {
            "type": "native",
            "native": {"query": statement},
            "database": database_id,
        },
        "display": "table",
        "visualization_settings": {},
    }


def matching_views(views: list[str], prefix: str) -> list[str]:
    return [name for name in views if name.startswith(prefix) and name.replace("_", "").isalnum()]


def card_layout(index: int, card_id: int) -> dict:
    return {
        "id": -1 - index,
        "card_id": card_id,
        "row": index * 8,
        "col": 0,
        "size_x": 12,
        "size_y": 8,
    }


def ensure_dashboards(client, database_id: int, views: list[str]) -> None:
    existing = client.get("/api/dashboard")
    existing.raise_for_status()
    existing_names = {row.get("name") for row in existing.json()}
    for spec in DASHBOARDS:
        if spec["name"] in existing_names:
            continue
        matched = matching_views(views, spec["prefix"])
        if matched:
            _create_dashboard(client, spec, matched, database_id)


def _create_dashboard(client, spec: dict, views: list[str], database_id: int) -> None:
    dashboard = client.post("/api/dashboard", json={"name": spec["name"]})
    dashboard.raise_for_status()
    dashboard_id = dashboard.json()["id"]
    cards = []
    for index, view in enumerate(views):
        created = client.post(
            "/api/card",
            json=card_query(database_id, f"{spec['name']} {view}", spec["sql"].format(view=view)),
        )
        created.raise_for_status()
        cards.append(card_layout(index, created.json()["id"]))
    client.put(f"/api/dashboard/{dashboard_id}/cards", json={"cards": cards}).raise_for_status()
