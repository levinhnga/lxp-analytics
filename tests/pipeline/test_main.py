import pipeline.__main__ as pipeline_main
from pipeline.embed import main


def test_pipeline_entrypoint_runs_the_embed_job():
    assert pipeline_main.main is main
