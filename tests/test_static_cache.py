"""Phones kept an old stylesheet next to a new page: static files and the page must always be revalidated."""
from fastapi.testclient import TestClient

from test_api import app  # noqa: F401  (fixture)


def test_static_files_page_and_worker_are_always_revalidated(app):
    c = TestClient(app)
    for path in ("/", "/sw.js", "/static/styles.css", "/static/app.js", "/static/img/logo.svg"):
        r = c.get(path)
        assert r.status_code == 200, path
        assert r.headers.get("cache-control") == "no-cache", f"{path}: {r.headers.get('cache-control')}"


def test_page_links_versioned_assets_so_stale_copies_are_dropped(app):
    html = TestClient(app).get("/").text
    assert "/static/styles.css?v=" in html and "/static/app.js?v=" in html
