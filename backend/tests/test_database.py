from unittest.mock import patch

import pytest

from app.database import get_engine


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_render_url_uses_psycopg_and_retains_tls(monkeypatch, scheme):
    monkeypatch.setenv(
        "DATABASE_URL", f"{scheme}://user:password@host/db?sslmode=require"
    )
    get_engine.cache_clear()
    try:
        with patch("app.database.create_engine") as create:
            get_engine()
        create.assert_called_once_with(
            "postgresql+psycopg://user:password@host/db?sslmode=require",
            pool_pre_ping=True,
        )
    finally:
        get_engine.cache_clear()
