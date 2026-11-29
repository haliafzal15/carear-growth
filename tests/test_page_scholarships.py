from backend.app.page_scholarships import _parse_ids


def test_parse_ids_skips_invalid_and_duplicates():
    a = "a8f58fd5-1319-45dc-a4a2-2b9bd45156b1"
    ids = _parse_ids(f"{a},not-a-uuid,,{a}")
    assert [str(i) for i in ids] == [a]
