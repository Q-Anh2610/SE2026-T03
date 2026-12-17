"""Chạy từ backend/: python -m app.export_openapi."""

import json
from pathlib import Path

from app.core.config import Settings
from app.main import create_app


def contract_app(*, text_search_source="mock", image_search_source="mock", feedback_source="mock", text_search_mode="clip"):
    return create_app(Settings(
        _env_file=None, name="3D Asset Semantic Search API", env="development",
        debug=False, mock_api_enabled=True, asset_list_source="database", cors_origins=[],
        text_search_source=text_search_source,
        text_search_mode=text_search_mode,
        image_search_source=image_search_source,
        feedback_source=feedback_source,
    ))


def main() -> None:
    root = Path(__file__).resolve().parents[2] / "docs"
    for source, image, filename in (("mock", "mock", "openapi.json"), ("service", "mock", "openapi-text-search.json"),
                                    ("service", "service", "openapi-image-search.json")):
        (root / filename).write_text(
            json.dumps(contract_app(text_search_source=source, image_search_source=image).openapi(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print("Exported docs/" + filename)
    (root / "openapi-feedback.json").write_text(
        json.dumps(contract_app(text_search_source="service", image_search_source="service",
            feedback_source="database").openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    print("Exported docs/openapi-feedback.json")
    (root / "openapi-text-rrf.json").write_text(
        json.dumps(contract_app(text_search_source="service", text_search_mode="rrf",
            image_search_source="service", feedback_source="database").openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    print("Exported docs/openapi-text-rrf.json")


if __name__ == "__main__":
    main()
