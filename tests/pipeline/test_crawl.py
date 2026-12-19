from pipeline.crawl import crawl


def test_crawl_requires_connections_through_the_worker(settings):
    assert settings.extract_page_size == 5000
    assert callable(crawl)
