import json
from typing import Any, Dict, List

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.schemas.ai_tutor import (
    AIFeedbackResponse,
    ChatMessage,
    ConversationMode,
    ConversationModeInfo,
    GrammarMistake,
)

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
]

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

CONVERSATION_MODES: List[ConversationModeInfo] = [
    ConversationModeInfo(
        mode=ConversationMode.DAILY_CONVERSATION,
        title="Daily Conversation",
        description="Everyday small talk, routines, hobbies, and casual chats.",
        starter_prompt="Hi! How has your day been going so far?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.JOB_INTERVIEW,
        title="Job Interview",
        description="Role fit, strengths, achievements, and behavioral questions.",
        starter_prompt="Welcome! Could you briefly tell me why you're interested in this role?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.HR_INTERVIEW,
        title="HR Interview",
        description="Culture fit, teamwork, salary expectations, and career goals.",
        starter_prompt="Thanks for joining today. What motivates you most in a workplace?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.TECHNICAL_INTERVIEW,
        title="Technical Interview",
        description="Explaining projects, problem-solving, and technical decisions clearly.",
        starter_prompt="Can you walk me through a challenging technical problem you solved recently?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.OFFICE_MEETINGS,
        title="Office Meetings",
        description="Sharing status updates, clarifying tasks, and polite disagreements.",
        starter_prompt="Let's start our stand-up. What are you focusing on today?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.SHOPPING_CONVERSATIONS,
        title="Shopping Conversations",
        description="Asking about prices, sizes, returns, and polite requests.",
        starter_prompt="Hello! Welcome to our store. Are you looking for anything specific today?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.TRAVEL_CONVERSATIONS,
        title="Travel Conversations",
        description="Airport check-in, hotel reservations, directions, and dining.",
        starter_prompt="Good morning! How can I assist you with your travel plans today?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.SELF_INTRODUCTION,
        title="Self-Introduction",
        description="Introducing yourself confidently in classes, networking, or interviews.",
        starter_prompt="I'd love to get to know you. How would you introduce yourself in 30 seconds?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.GROUP_DISCUSSION,
        title="Group Discussion",
        description="Presenting opinions, agreeing politely, and summarizing viewpoints.",
        starter_prompt="Our topic today is remote work vs. office work. What is your perspective?",
    ),
    ConversationModeInfo(
        mode=ConversationMode.GENERAL_COMMUNICATION,
        title="General Communication",
        description="Open-ended fluency practice on any topic you choose.",
        starter_prompt="What topic would you like to practice talking about today?",
    ),
]


def parse_json_payload(raw_text: str) -> Dict[str, Any]:
    """Parse JSON returned by Gemini, stripping markdown fences if present."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return json.loads(cleaned)


async def _call_gemini(
    *,
    system_instruction: str,
    user_prompt: str,
    expect_json: bool = False,
) -> str:
    settings = get_settings()
    api_key = settings.resolved_gemini_key
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Google Gemini API key is not configured on the server. "
                "Add your GEMINI_API_KEY in backend/.env and restart uvicorn."
            ),
        )

    generation_config: Dict[str, Any] = {"temperature": 0.6}
    if expect_json:
        generation_config["responseMimeType"] = "application/json"

    body = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": generation_config,
    }

    last_status = 502
    resp = None
    async with httpx.AsyncClient(timeout=30.0) as client:
        for model in GEMINI_MODELS:
            try:
                r = await client.post(
                    f"{GEMINI_API_BASE}/{model}:generateContent?key={api_key}",
                    json=body,
                )
            except httpx.TimeoutException:
                continue
            if r.status_code == 200:
                resp = r
                break
            last_status = r.status_code
            if r.status_code not in (404, 429, 500, 503):
                break

    if resp is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini API error (status {last_status}). Please try again.",
        )

    candidates = resp.json().get("candidates", [])
    if not candidates:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI tutor returned an empty response.",
        )
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts).strip()


async def generate_quick_chat(prompt: str, preferred_language: str = "en") -> str:
    lang_note = (
        "Provide clear English examples, and include brief Tamil explanations where helpful."
        if preferred_language == "ta"
        else "Keep explanations clear, simple, and encouraging in English."
    )
    system = (
        "You are FLUENTO's supportive English communication teacher. "
        f"Help the learner clearly and concisely. {lang_note}"
    )
    return await _call_gemini(system_instruction=system, user_prompt=prompt)


async def generate_tutor_turn(
    *,
    mode: ConversationMode,
    message: str,
    history: List[ChatMessage],
    preferred_language: str = "en",
) -> Dict[str, str]:
    lang_note = (
        "If offering a gentle_tip, you may include a short Tamil translation/note."
        if preferred_language == "ta"
        else "Write all tips in clear, simple English."
    )
    history_text = "\n".join(
        f"{m.role.upper()}: {m.content}" for m in history[-10:]
    )
    system = (
        "You are FLUENTO's friendly, supportive English Speaking Tutor. "
        f"Roleplay scenario: {mode.value.replace('_', ' ')}. "
        "Keep the conversation flowing naturally without interrupting unnecessarily. "
        f"{lang_note} "
        "Return valid JSON with exact keys: "
        '{"reply": "...", "gentle_tip": "...", "vocabulary_suggestion": "...", "better_sentence": "..."}.'
    )
    user_prompt = (
        f"Conversation so far:\n{history_text}\n\n"
        f"Learner's latest message: {message}"
    )
    raw = await _call_gemini(
        system_instruction=system,
        user_prompt=user_prompt,
        expect_json=True,
    )
    parsed = parse_json_payload(raw)
    return {
        "reply": str(parsed.get("reply", "")),
        "gentle_tip": str(parsed.get("gentle_tip", "")),
        "vocabulary_suggestion": str(parsed.get("vocabulary_suggestion", "")),
        "better_sentence": str(parsed.get("better_sentence", "")),
    }


async def generate_conversation_feedback(
    *,
    session_id: str,
    mode: ConversationMode,
    messages: List[ChatMessage],
    preferred_language: str = "en",
) -> AIFeedbackResponse:
    transcript = "\n".join(f"{m.role.upper()}: {m.content}" for m in messages)
    lang_note = (
        "Include helpful Tamil explanations alongside English feedback."
        if preferred_language == "ta"
        else "Provide clear, encouraging feedback in English."
    )
    system = (
        "You are FLUENTO's supportive English teacher reviewing a practice conversation. "
        f"Scenario: {mode.value.replace('_', ' ')}. {lang_note} "
        "Return valid JSON matching: "
        '{"grammar_mistakes": [{"original": "...", "correction": "...", "explanation": "..."}], '
        '"better_sentences": ["..."], "new_vocabulary": ["word - meaning"], '
        '"communication_feedback": "...", "practice_recommendations": ["..."]}.'
    )
    raw = await _call_gemini(
        system_instruction=system,
        user_prompt=f"Conversation transcript:\n{transcript}",
        expect_json=True,
    )
    parsed = parse_json_payload(raw)
    mistakes = [
        GrammarMistake(**m)
        for m in parsed.get("grammar_mistakes", [])
        if isinstance(m, dict) and "original" in m and "correction" in m
    ]
    return AIFeedbackResponse(
        session_id=session_id,
        grammar_mistakes=mistakes,
        better_sentences=[str(s) for s in parsed.get("better_sentences", [])],
        new_vocabulary=[str(v) for v in parsed.get("new_vocabulary", [])],
        communication_feedback=str(parsed.get("communication_feedback", "")),
        practice_recommendations=[
            str(r) for r in parsed.get("practice_recommendations", [])
        ],
    )


async def analyze_one_minute_speech_ai(
    *,
    topic: str,
    transcript: str,
    word_count: int,
    wpm: float,
    preferred_language: str = "en",
) -> Dict[str, Any]:
    lang_note = (
        "Include brief Tamil explanations in personalized_feedback if helpful."
        if preferred_language == "ta"
        else "Write feedback in clear, encouraging English."
    )
    system = (
        "You are FLUENTO's speaking coach analyzing a learner's 1-minute English speech transcript. "
        f"{lang_note} "
        "Do NOT invent pronunciation scores. Focus strictly on grammar, vocabulary usage, "
        "better expressions, and communication clarity. Return valid JSON: "
        '{"grammar_mistakes": [{"original": "...", "correction": "...", "explanation": "..."}], '
        '"vocabulary_highlights": ["..."], "better_expressions": ["..."], '
        '"fluency_indicators": ["..."], "personalized_feedback": "..."}.'
    )
    user_prompt = (
        f"Topic: {topic}\n"
        f"Word count: {word_count}, Pace: {wpm} WPM\n"
        f"Transcript: {transcript}"
    )
    raw = await _call_gemini(
        system_instruction=system,
        user_prompt=user_prompt,
        expect_json=True,
    )
    return parse_json_payload(raw)
