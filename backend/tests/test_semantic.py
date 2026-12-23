import pytest

from backend.app.services.semantic import extract_critical_markers


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("Plants do not need 5 kg of salt.", "en", {"not", "5kg"}),
        ("Les plantes ne sont pas à 20 °C.", "fr", {"ne", "pas", "20°c"}),
        ("لا تحتاج النباتات إلى ٣٠٪ من الماء", "ar", {"لا", "٣٠٪"}),
    ],
)
def test_extracts_negation_and_numeric_markers(text, language, expected):
    assert expected.issubset(extract_critical_markers(text, language))


def test_unsupported_language_is_rejected():
    with pytest.raises(ValueError):
        extract_critical_markers("Hello", "es")
