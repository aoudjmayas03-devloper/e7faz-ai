from backend.app.services.evaluation import compare_transcripts


def test_evaluation_can_be_used_with_transcription_text():
    result = compare_transcripts(
        "La photosynthèse utilise la lumière",
        "La photosynthèse utilise la lumière",
    )
    assert result["score"] == 100.0
