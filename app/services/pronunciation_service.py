import base64
import json
from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.schemas.speech import (
    PhonemeAssessment,
    PronunciationAssessmentResponse,
    WordAssessment,
)

SUPPORTED_LOCALES = {"en-US", "en-GB", "en-IN", "en-AU"}


def parse_azure_pronunciation_payload(
    raw_json: Dict[str, Any],
    *,
    result_id: str,
    reference_text: str,
    locale: str,
    audio_storage_path: str = "",
) -> PronunciationAssessmentResponse:
    """Parse real Azure AI Speech Pronunciation Assessment response JSON."""
    recognition_status = raw_json.get("RecognitionStatus")
    nbest = raw_json.get("NBest", [])
    if recognition_status not in ("Success", None) and not nbest:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not recognize clear speech in the recording. Please speak closer to the microphone and try again.",
        )

    if not nbest:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No speech detected in the recording. Please try again.",
        )

    top = nbest[0]
    pa = top.get("PronunciationAssessment", {})
    recognized_text = top.get("Display", top.get("Lexical", ""))

    overall_score = round(float(pa.get("PronScore", 0.0)), 1)
    accuracy_score = round(float(pa.get("AccuracyScore", 0.0)), 1)
    fluency_score = (
        round(float(pa["FluencyScore"]), 1)
        if pa.get("FluencyScore") is not None
        else None
    )
    completeness_score = (
        round(float(pa["CompletenessScore"]), 1)
        if pa.get("CompletenessScore") is not None
        else None
    )
    prosody_score = (
        round(float(pa["ProsodyScore"]), 1)
        if pa.get("ProsodyScore") is not None
        else None
    )

    word_breakdown: List[WordAssessment] = []
    correctly_pronounced: List[str] = []
    difficult_words: List[str] = []
    incorrect_sounds_set = set()
    suggested_corrections: List[str] = []

    for w in top.get("Words", []):
        w_text = w.get("Word", "")
        w_pa = w.get("PronunciationAssessment", {})
        w_acc = round(float(w_pa.get("AccuracyScore", 0.0)), 1)
        err_type = str(w_pa.get("ErrorType", "None"))

        phonemes: List[PhonemeAssessment] = []
        for p in w.get("Phonemes", []):
            p_sym = p.get("Phoneme", "")
            p_acc = round(
                float(p.get("PronunciationAssessment", {}).get("AccuracyScore", 0.0)),
                1,
            )
            phonemes.append(PhonemeAssessment(phoneme=p_sym, accuracy_score=p_acc))
            if p_acc < 75.0 and p_sym:
                incorrect_sounds_set.add(f"/{p_sym}/ in '{w_text}'")

        word_breakdown.append(
            WordAssessment(
                word=w_text,
                accuracy_score=w_acc,
                error_type=err_type,
                phonemes=phonemes,
            )
        )

        if w_acc >= 80.0 and err_type == "None":
            correctly_pronounced.append(w_text)
        else:
            difficult_words.append(w_text)
            if err_type == "Omission":
                suggested_corrections.append(
                    f"You skipped the word '{w_text}'. Try reading the full phrase steadily."
                )
            elif err_type == "Insertion":
                suggested_corrections.append(
                    f"An extra word '{w_text}' was detected. Pause briefly before speaking."
                )
            else:
                low_phonemes = [ph.phoneme for ph in phonemes if ph.accuracy_score < 75.0]
                if low_phonemes:
                    suggested_corrections.append(
                        f"Focus on '{w_text}' (accuracy {w_acc}%), especially sounds: /{', /'.join(low_phonemes)}/."
                    )
                else:
                    suggested_corrections.append(
                        f"Practice '{w_text}' slowly using the audio guide (accuracy {w_acc}%)."
                    )

    practice_recommendations: List[str] = []
    if accuracy_score < 75:
        practice_recommendations.append(
            "Use the 'Slow Playback' audio button and repeat syllable by syllable."
        )
    if fluency_score is not None and fluency_score < 75:
        practice_recommendations.append(
            "Practice speaking the full phrase smoothly without long mid-word pauses."
        )
    if completeness_score is not None and completeness_score < 90:
        practice_recommendations.append(
            "Make sure you pronounce every word in the prompt from start to finish."
        )
    if not practice_recommendations:
        practice_recommendations.append(
            "Great articulation! Try a longer sentence or practice in AI Tutor mode."
        )

    return PronunciationAssessmentResponse(
        result_id=result_id,
        reference_text=reference_text,
        recognized_text=recognized_text,
        locale=locale,
        overall_score=overall_score,
        accuracy_score=accuracy_score,
        fluency_score=fluency_score,
        completeness_score=completeness_score,
        prosody_score=prosody_score,
        correctly_pronounced_words=correctly_pronounced,
        difficult_words=difficult_words,
        incorrect_sounds=sorted(incorrect_sounds_set),
        word_breakdown=word_breakdown,
        suggested_corrections=suggested_corrections,
        practice_recommendations=practice_recommendations,
        audio_storage_path=audio_storage_path,
        created_at=datetime.now(timezone.utc),
    )


async def assess_pronunciation_azure(
    audio_bytes: bytes,
    reference_text: str,
    *,
    result_id: str,
    locale: str = "en-US",
    content_type: str = "audio/wav",
    audio_storage_path: str = "",
) -> PronunciationAssessmentResponse:
    """Assess pronunciation using Azure AI Speech Pronunciation Assessment REST API."""
    settings = get_settings()
    azure_key = settings.resolved_azure_key
    if not azure_key or not settings.azure_speech_region:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Azure AI Speech Pronunciation Assessment is not configured on the server. "
                "Set AZURE_SPEECH_KEY and AZURE_SPEECH_REGION in backend/.env."
            ),
        )

    resolved_locale = locale if locale in SUPPORTED_LOCALES else "en-US"
    pa_config = {
        "ReferenceText": reference_text,
        "GradingSystem": "HundredMark",
        "Granularity": "Phoneme",
        "Dimension": "Comprehensive",
        "EnableMiscue": True,
        "EnableProsodyAssessment": resolved_locale == "en-US",
    }
    pa_header = base64.b64encode(json.dumps(pa_config).encode("utf-8")).decode("ascii")

    url = (
        f"https://{settings.azure_speech_region}.stt.speech.microsoft.com"
        f"/speech/recognition/conversation/cognitiveservices/v1"
        f"?language={resolved_locale}&format=detailed"
    )
    headers = {
        "Ocp-Apim-Subscription-Key": azure_key,
        "Content-Type": f"{content_type}; codecs=audio/pcm; samplerate=16000"
        if "wav" in content_type
        else content_type,
        "Accept": "application/json",
        "Pronunciation-Assessment": pa_header,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(url, headers=headers, content=audio_bytes)
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Pronunciation assessment service timed out. Please try again.",
            )

    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Pronunciation assessment service error (status {resp.status_code}).",
        )

    return parse_azure_pronunciation_payload(
        resp.json(),
        result_id=result_id,
        reference_text=reference_text,
        locale=resolved_locale,
        audio_storage_path=audio_storage_path,
    )
