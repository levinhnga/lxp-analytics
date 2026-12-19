from metabase.setup import DASHBOARDS, card_query, setup


def test_metabase_cards_read_tenant_views_only():
    for spec in DASHBOARDS:
        query = card_query(1, spec["name"], spec["sql"].format(view="learners_by_country__simzy_9f8b6d2e"))
        statement = query["dataset_query"]["native"]["query"].lower()
        assert "metabase." in statement
        assert "email" not in statement
        assert "prompt" not in statement or "prompt_section" in statement


def test_setup_skips_without_metabase_passwords(settings, capsys):
    assert setup(settings) == 0
    assert "Dashboards were not created" in capsys.readouterr().out
