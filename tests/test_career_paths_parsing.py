from backend.app.routers.chat import _parse_career_paths

RAW_PADDED = [
    {"title": "Computer Science", "description": "Study computing", "match": 95},
    {"title": "Business Administration", "description": "Manage a business", "match": 80},
    {"title": "Mathematics", "description": "Study numbers", "match": 75},
]


def test_short_conversation_caps_to_single_top_match():
    paths = _parse_career_paths(RAW_PADDED, student_turns=3)

    assert [p.title for p in paths] == ["Computer Science"]


def test_longer_conversation_keeps_all_supported_matches():
    paths = _parse_career_paths(RAW_PADDED, student_turns=6)

    assert [p.title for p in paths] == ["Computer Science", "Business Administration", "Mathematics"]


def test_default_student_turns_is_treated_as_short():
    paths = _parse_career_paths(RAW_PADDED)

    assert len(paths) == 1
