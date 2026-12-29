from typing import Dict, List, Tuple

from app.schemas.user import (
    AssessmentQuestion,
    LearningLevel,
    LevelAssessmentRequest,
    LevelAssessmentResult,
)

# Graded initial assessment bank (Beginner -> Advanced)
_ASSESSMENT_BANK: List[Tuple[AssessmentQuestion, int]] = [
    (
        AssessmentQuestion(
            id="q1",
            category="vocabulary",
            difficulty=LearningLevel.BEGINNER,
            prompt="Choose the correct word: 'I ____ coffee every morning.'",
            prompt_ta="சரியான சொல்லைத் தேர்ந்தெடுக்கவும்: 'I ____ coffee every morning.'",
            options=["drink", "drinks", "drinking", "drank"],
        ),
        0,
    ),
    (
        AssessmentQuestion(
            id="q2",
            category="vocabulary",
            difficulty=LearningLevel.BEGINNER,
            prompt="What is the opposite of 'generous'?",
            prompt_ta="'generous' (தாராளமான) என்ற சொல்லின் எதிர்ச்சொல் என்ன?",
            options=["kind", "selfish", "polite", "honest"],
        ),
        1,
    ),
    (
        AssessmentQuestion(
            id="q3",
            category="grammar",
            difficulty=LearningLevel.ELEMENTARY,
            prompt="Select the correct sentence:",
            prompt_ta="சரியான வாக்கியத்தைத் தேர்ந்தெடுக்கவும்:",
            options=[
                "She don't like waiting in traffic.",
                "She doesn't likes waiting in traffic.",
                "She doesn't like waiting in traffic.",
                "She not like waiting in traffic.",
            ],
        ),
        2,
    ),
    (
        AssessmentQuestion(
            id="q4",
            category="vocabulary",
            difficulty=LearningLevel.ELEMENTARY,
            prompt="Which word best fits: 'The instructions were very ____, so everyone understood.'",
            prompt_ta="பொருத்தமான சொல்: 'The instructions were very ____, so everyone understood.'",
            options=["clear", "blurry", "crowded", "fragile"],
        ),
        0,
    ),
    (
        AssessmentQuestion(
            id="q5",
            category="usage",
            difficulty=LearningLevel.INTERMEDIATE,
            prompt="In an office meeting, how do you politely ask someone to repeat a point?",
            prompt_ta="அலுவலக கூட்டத்தில் ஒரு கருத்தை மீண்டும் கூற பணிவாகக் கேட்பது எப்படி?",
            options=[
                "Say it again now.",
                "Could you please clarify that last point?",
                "You spoke too fast, stop.",
                "I didn't hear, repeat.",
            ],
        ),
        1,
    ),
    (
        AssessmentQuestion(
            id="q6",
            category="vocabulary",
            difficulty=LearningLevel.INTERMEDIATE,
            prompt="What does 'reluctant' mean?",
            prompt_ta="'reluctant' என்பதன் பொருள் என்ன?",
            options=[
                "Very excited",
                "Unwilling or hesitant",
                "Completely certain",
                "Extremely fast",
            ],
        ),
        1,
    ),
    (
        AssessmentQuestion(
            id="q7",
            category="grammar",
            difficulty=LearningLevel.INTERMEDIATE,
            prompt="Choose the best completion: 'If I had known about the meeting, I ____ earlier.'",
            prompt_ta="சரியான தொடர்ச்சி: 'If I had known about the meeting, I ____ earlier.'",
            options=[
                "will arrive",
                "would arrive",
                "would have arrived",
                "arrived",
            ],
        ),
        2,
    ),
    (
        AssessmentQuestion(
            id="q8",
            category="vocabulary",
            difficulty=LearningLevel.ADVANCED,
            prompt="Choose the closest synonym for 'articulate' (when describing a speaker):",
            prompt_ta="'articulate' (தெளிவாகப் பேசும்) என்பதற்கு இணையான சொல்:",
            options=["eloquent", "hesitant", "ambiguous", "monotonous"],
        ),
        0,
    ),
    (
        AssessmentQuestion(
            id="q9",
            category="usage",
            difficulty=LearningLevel.ADVANCED,
            prompt="Select the most natural professional phrasing:",
            prompt_ta="மிகவும் இயல்பான தொழில்முறை வாக்கியத்தைத் தேர்ந்தெடுக்கவும்:",
            options=[
                "Please revert back to me on the same.",
                "Kindly do the needful at the earliest.",
                "Could you share an update by Friday afternoon?",
                "I am having a doubt regarding this.",
            ],
        ),
        2,
    ),
    (
        AssessmentQuestion(
            id="q10",
            category="vocabulary",
            difficulty=LearningLevel.ADVANCED,
            prompt="What does 'mitigate' mean in 'measures to mitigate risk'?",
            prompt_ta="'measures to mitigate risk' என்பதில் 'mitigate' என்றால் என்ன?",
            options=[
                "Increase severely",
                "Make less severe or painful",
                "Ignore completely",
                "Postpone indefinitely",
            ],
        ),
        1,
    ),
]


def get_assessment_questions() -> List[AssessmentQuestion]:
    """Return assessment questions without answer keys."""
    return [q for q, _ in _ASSESSMENT_BANK]


def evaluate_assessment(request: LevelAssessmentRequest) -> LevelAssessmentResult:
    """Evaluate user answers and assign an approximate learning level."""
    answer_key: Dict[str, int] = {q.id: idx for q, idx in _ASSESSMENT_BANK}
    total = len(_ASSESSMENT_BANK)
    correct = 0

    for ans in request.answers:
        expected = answer_key.get(ans.question_id)
        if expected is not None and ans.selected_index == expected:
            correct += 1

    accuracy = round((correct / total) * 100, 1) if total else 0.0

    # Combine objective score with speaking confidence (1-5) for tie-breaking
    if correct <= 3:
        level = LearningLevel.BEGINNER
        summary = "Great starting point! We will focus on everyday words, clear pronunciation, and simple sentences."
        summary_ta = "சிறந்த தொடக்கம்! அன்றாடச் சொற்கள், தெளிவான உச்சரிப்பு மற்றும் எளிய வாக்கியங்களில் கவனம் செலுத்துவோம்."
    elif correct <= 5:
        level = LearningLevel.ELEMENTARY
        summary = "You have a solid foundation! We will build your active vocabulary and speaking fluency."
        summary_ta = "உங்களுக்கு நல்ல அடிப்படை உள்ளது! உங்கள் சொற்களஞ்சியத்தையும் சரளமாகப் பேசும் திறனையும் வளர்ப்போம்."
    elif correct <= 8:
        level = LearningLevel.INTERMEDIATE
        summary = "Good command of English! Let's sharpen your articulation, interview confidence, and natural expressions."
        summary_ta = "நல்ல ஆங்கில அறிவு! உங்கள் உச்சரிப்பு, நேர்காணல் தன்னம்பிக்கை மற்றும் இயல்பான வெளிப்பாடுகளை மேம்படுத்துவோம்."
    else:
        level = LearningLevel.ADVANCED
        summary = "Strong English proficiency! We will refine nuanced vocabulary, executive communication, and accent clarity."
        summary_ta = "உயர்ந்த ஆங்கிலத் திறன்! நுட்பமான சொற்கள் மற்றும் தொழில்முறை உரையாடலை மேலும் மெருகேற்றுவோம்."

    return LevelAssessmentResult(
        assigned_level=level,
        score=correct,
        total_questions=total,
        accuracy_percent=accuracy,
        summary=summary,
        summary_ta=summary_ta,
    )
