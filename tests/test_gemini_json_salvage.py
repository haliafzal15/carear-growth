import pytest

from backend.shared.ai_handler.gemini_handler import GeminiError, GeminiHandler

COMPLETE_TABLE_JSON = (
    '{"on_topic": true, "reply": "Here are a few technical universities.", '
    '"table": {"headers": ["University", "Country", "Focus"], "rows": ['
    '["MIT", "USA", "Engineering"], '
    '["ETH Zurich", "Switzerland", "Science"], '
    '["Technical University of Munich", "Germany", "Engineering"]'
    "]}}"
)

TRUNCATED_TABLE_JSON = COMPLETE_TABLE_JSON[
    : COMPLETE_TABLE_JSON.index('["Technical U') + len('["Technical U')
]


def test_parse_json_salvages_truncated_table_and_drops_incomplete_row():
    parsed = GeminiHandler._parse_json(TRUNCATED_TABLE_JSON)

    assert parsed["on_topic"] is True
    assert parsed["reply"] == "Here are a few technical universities."
    assert parsed["table"]["headers"] == ["University", "Country", "Focus"]
    assert parsed["table"]["rows"] == [
        ["MIT", "USA", "Engineering"],
        ["ETH Zurich", "Switzerland", "Science"],
    ]


def test_parse_json_keeps_intact_complete_table():
    parsed = GeminiHandler._parse_json(COMPLETE_TABLE_JSON)

    assert parsed["on_topic"] is True
    assert parsed["reply"] == "Here are a few technical universities."
    assert parsed["table"]["rows"] == [
        ["MIT", "USA", "Engineering"],
        ["ETH Zurich", "Switzerland", "Science"],
        ["Technical University of Munich", "Germany", "Engineering"],
    ]


def test_parse_json_strips_think_blocks_and_code_fences():
    raw = '<think>Reasoning...</think>\n```json\n{"on_topic": true, "reply": "All good", "table": null}\n```'
    parsed = GeminiHandler._parse_json(raw)

    assert parsed == {"on_topic": True, "reply": "All good", "table": None}


def test_parse_json_raises_on_garbage_non_json():
    with pytest.raises(GeminiError, match="Gemini did not return JSON"):
        GeminiHandler._parse_json("definitely not json at all")


def test_parse_json_plain_text_fallback_wraps_prose_as_on_topic_reply():
    prose = "Sure! Here's some career guidance with no JSON envelope at all."

    parsed = GeminiHandler._parse_json(prose, plain_text_ok=True)

    assert parsed == {"on_topic": True, "reply": prose, "table": None}


def test_parse_json_plain_text_fallback_does_not_mask_broken_json():
    with pytest.raises(GeminiError, match="Gemini did not return JSON"):
        GeminiHandler._parse_json("{not even close to json", plain_text_ok=True)
