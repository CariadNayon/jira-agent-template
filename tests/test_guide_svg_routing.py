"""The guide image route serves PNGs and SVG illustrations and rejects everything else."""
import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException

from jira_agent import web
from jira_agent.web import guide_image


ROOT = Path(__file__).resolve().parents[1]
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>'


def test_svg_images_are_served_with_correct_mime(tmp_path, monkeypatch):
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "example.svg").write_bytes(SVG)
    monkeypatch.setattr(web, "_STATIC", tmp_path)
    response = asyncio.run(guide_image("example.svg"))
    assert response.media_type == "image/svg+xml"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.body == SVG


def test_existing_png_still_works():
    response = asyncio.run(guide_image("create_new_token.png"))
    assert response.media_type == "image/png"
    assert response.body.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10]))


@pytest.mark.parametrize("name", ["../web.py", "nope.svg", "web.html", "upper.SVG"])
def test_other_paths_are_rejected(name):
    with pytest.raises(HTTPException) as caught:
        asyncio.run(guide_image(name))
    assert caught.value.status_code == 404
