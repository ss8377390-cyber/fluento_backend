from typing import List

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.speech import PronunciationPrompt

router = APIRouter(prefix="/pronunciation", tags=["Pronunciation Prompts"])

_CURATED_PROMPTS: List[PronunciationPrompt] = [
    PronunciationPrompt(
        prompt_id="p1",
        text="articulate",
        phonetic="/ɑːrˈtɪk.jə.lət/",
        tamil_hint="தெளிவாக வெளிப்படுத்தும்",
        category="word",
        difficulty_level="intermediate",
    ),
    PronunciationPrompt(
        prompt_id="p2",
        text="schedule",
        phonetic="/ˈʃed.juːl/ or /ˈskedʒ.uːl/",
        tamil_hint="கால அட்டவணை",
        category="word",
        difficulty_level="elementary",
    ),
    PronunciationPrompt(
        prompt_id="p3",
        text="Could you please clarify the project timeline?",
        phonetic="/kʊd juː pliːz ˈklær.ɪ.faɪ ðə ˈprɒdʒ.ekt ˈtaɪm.laɪn/",
        tamil_hint="திட்ட கால அளவைத் தெளிவுபடுத்த முடியுமா?",
        category="sentence",
        difficulty_level="elementary",
    ),
    PronunciationPrompt(
        prompt_id="p4",
        text="I am confident about collaborating with cross-functional teams.",
        phonetic="/aɪ æm ˈkɒn.fɪ.dənt əˈbaʊt kəˈlæb.ə.reɪ.tɪŋ/",
        tamil_hint="பல்வேறு அணிகளுடன் இணைந்து பணியாற்றுவதில் எனக்கு நம்பிக்கை உள்ளது.",
        category="sentence",
        difficulty_level="intermediate",
    ),
    PronunciationPrompt(
        prompt_id="p5",
        text="Thank you for your generous feedback and support.",
        phonetic="/θæŋk juː fɔːr jʊər ˈdʒen.ər.əs ˈfiːd.bæk/",
        tamil_hint="உங்கள் தாராளமான கருத்துக்கும் ஆதரவிற்கும் நன்றி.",
        category="sentence",
        difficulty_level="beginner",
    ),
]


@router.get("/prompts", response_model=List[PronunciationPrompt])
async def get_pronunciation_prompts(
    _: AuthenticatedUser = Depends(get_current_user),
):
    return _CURATED_PROMPTS
