from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app, sanitize_filename, validate_pinterest_url

client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_page() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Pinterest Video Downloader" in response.text


@pytest.mark.parametrize(
    "valid_url",
    [
        "https://www.pinterest.com/pin/123456789/",
        "https://id.pinterest.com/pin/987654321/",
        "https://pin.it/abc123XYZ",
    ],
)
def test_validate_pinterest_url_valid(valid_url: str) -> None:
    assert validate_pinterest_url(valid_url) == valid_url


@pytest.mark.parametrize(
    "invalid_url",
    [
        "",
        "   ",
        "not-a-url",
        "ftp://pinterest.com/pin/123/",
        "https://example.com/pin/123/",
        "https://notpinterest.com/pin/123/",
    ],
)
def test_validate_pinterest_url_invalid(invalid_url: str) -> None:
    response = client.post("/api/info", json={"url": invalid_url})
    assert response.status_code == 400


def test_sanitize_filename() -> None:
    assert sanitize_filename("My Cool Video! #1") == "My_Cool_Video_1"
    assert sanitize_filename("!!!") == "pinterest_video"


def test_get_video_info_mocked() -> None:
    fake_info = {
        "title": "Sample Pin Video",
        "thumbnail": "https://i.pinimg.com/thumb.jpg",
        "duration": 15.5,
        "uploader": "creator",
        "webpage_url": "https://www.pinterest.com/pin/123456789/",
        "formats": [
            {
                "format_id": "v1",
                "vcodec": "h264",
                "width": 720,
                "height": 1280,
                "ext": "mp4",
                "filesize": 2 * 1024 * 1024,
            }
        ],
    }

    with patch("app.main._extract_info_sync", return_value=fake_info):
        response = client.post(
            "/api/info",
            json={"url": "https://www.pinterest.com/pin/123456789/"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Sample Pin Video"
    assert data["duration"] == 15.5
    assert len(data["formats"]) == 1
    assert data["formats"][0]["resolution"] == "720x1280"
    assert data["formats"][0]["filesize_mb"] == 2.0
