from metabase.dashboards import DASHBOARDS, card_layout, card_query, matching_views


def test_metabase_cards_read_tenant_views_only():
    for spec in DASHBOARDS:
        query = card_query(1, spec["name"], spec["sql"].format(view="learners_by_country__simzy_9f8b6d2e"))
        statement = query["dataset_query"]["native"]["query"].lower()
        assert "metabase." in statement
        assert "email" not in statement
        assert "prompt" not in statement or "prompt_section" in statement


def test_matching_views_keeps_safe_tenant_names():
    views = [
        "learners_by_country__simzy_9f8b6d2e",
        "learners_by_country__bad-name",
        "prompt_usage__simzy_9f8b6d2e",
    ]
    assert matching_views(views, "learners_by_country__") == ["learners_by_country__simzy_9f8b6d2e"]


def test_card_layout_stacks_cards_vertically():
    assert card_layout(1, 9) == {
        "id": -2,
        "card_id": 9,
        "row": 8,
        "col": 0,
        "size_x": 12,
        "size_y": 8,
    }
