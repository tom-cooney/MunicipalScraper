import pytest

from providers.civicinfo_bc import classify_contact_role, validate_email


@pytest.mark.parametrize(
    ("title", "expected_rank", "expected_score"),
    [
        ("Chief Administrative Officer", 1, 100),
        ("City Manager", 3, 90),
        ("Senior Administrative Officer", 4, 90),
        ("Municipal Administrator", 2, 90),
        ("Administrator", 5, 75),
        ("Mayor", None, None),
    ],
)
def test_classify_contact_role(title: str, expected_rank: int | None, expected_score: int | None) -> None:
    result = classify_contact_role(title)
    assert result is not None if expected_rank is not None else result is None
    if result is None:
        return
    assert result["rank"] == expected_rank
    assert result["score"] == expected_score


def test_validate_email() -> None:
    assert validate_email("jane.doe@example.com") is True
    assert validate_email("not-an-email") is False
    assert validate_email("jane@") is False
