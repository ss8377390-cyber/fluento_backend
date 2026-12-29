from datetime import datetime, timezone
from typing import List, Set

from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.challenge import (
    Challenge30DaysResponse,
    ChallengeDayPlan,
    ChallengeFinalReport,
    CompleteChallengeDayRequest,
)
from app.services.gamification_service import GamificationService
from app.services.srs_service import SRSService

_DAY_THEMES = [
    "Everyday Greetings & Clarity",
    "Work & Collaboration Essentials",
    "Confident Self-Introduction",
    "Polite Clarifications",
    "Time & Reliability",
    "Active Listening Responses",
    "Week 1 Assessment & Review",
    "Sharing Opinions Clearly",
    "Problem-Solving Language",
    "Handling Feedback Gracefully",
    "Interview Foundations",
    "Describing Achievements",
    "Workplace Meetings",
    "Week 2 Assessment & Review",
    "Persuasive Communication",
    "Negotiation & Compromise",
    "Technical Explanations",
    "Customer Empathy",
    "Travel & Hospitality",
    "Decision-Making Phrases",
    "Week 3 Assessment & Review",
    "Handling Tough Questions",
    "Group Discussion Fluency",
    "Concise Summaries",
    "Proactive Leadership",
    "Risk & Solution Framing",
    "Storytelling in Interviews",
    "Week 4 Assessment & Review",
    "Executive Polish",
    "Final 30-Day Fluency Milestone",
]


class ChallengeService:
    """Manages the 30-Day English Fluency Challenge and final performance report."""

    def __init__(self, vocab_repo: VocabularyRepository | None = None) -> None:
        self.vocab_repo = vocab_repo or VocabularyRepository()
        self.gamification = GamificationService()
        self.srs_service = SRSService(self.vocab_repo)

    def _build_curriculum(self) -> List[ChallengeDayPlan]:
        words = self.vocab_repo.list_all_words()
        plans: List[ChallengeDayPlan] = []
        total_words = len(words)

        for day in range(1, 31):
            start = ((day - 1) * 3) % max(total_words, 1)
            day_words = [
                words[(start + i) % total_words].word_id
                for i in range(min(10, total_words))
            ]
            first_word = words[start % total_words] if words else None
            phrase = (
                first_word.example_sentences[0].sentence
                if first_word and first_word.example_sentences
                else "Clear communication builds confidence every day."
            )
            is_weekly = day in (7, 14, 21, 28, 30)
            plans.append(
                ChallengeDayPlan(
                    day=day,
                    title=_DAY_THEMES[day - 1],
                    vocab_word_ids=day_words,
                    pronunciation_phrase=phrase,
                    vocabulary_exercise="Complete today's 8-question vocabulary quiz.",
                    speaking_prompt=f"Speak for 1 minute about: {_DAY_THEMES[day - 1]}",
                    is_weekly_assessment=is_weekly,
                )
            )
        return plans

    def get_30_day_challenge(self, uid: str) -> Challenge30DaysResponse:
        plans = self._build_curriculum()
        prog_doc = (
            self.vocab_repo.db.collection("challenge_progress").document(uid).get()
        )
        data = prog_doc.to_dict() if prog_doc.exists else {}
        completed_set: Set[int] = set(data.get("completed_days_list", []))

        for p in plans:
            p.completed = p.day in completed_set

        current_day = min(len(completed_set) + 1, 30)
        badge_earned = len(completed_set) >= 24

        return Challenge30DaysResponse(
            current_day=current_day,
            completed_days=len(completed_set),
            days=plans,
            completion_badge_earned=badge_earned,
        )

    def complete_day(
        self, uid: str, payload: CompleteChallengeDayRequest
    ) -> Challenge30DaysResponse:
        doc_ref = self.vocab_repo.db.collection("challenge_progress").document(uid)
        existing = doc_ref.get()
        data = existing.to_dict() if existing.exists else {}
        completed_list: List[int] = sorted(
            set(list(data.get("completed_days_list", [])) + [payload.day])
        )
        badge_earned = len(completed_list) >= 24

        doc_ref.set(
            {
                "uid": uid,
                "completed_days_list": completed_list,
                "current_day": min(len(completed_list) + 1, 30),
                "badge_earned": badge_earned,
                "updated_at": datetime.now(timezone.utc),
            }
        )

        self.gamification.record_daily_activity(uid)
        self.gamification.evaluate_and_unlock_badges(
            uid, challenge_completed=badge_earned
        )
        return self.get_30_day_challenge(uid)

    def get_final_report(self, uid: str) -> ChallengeFinalReport:
        db = self.vocab_repo.db
        challenge = self.get_30_day_challenge(uid)
        user_doc = db.collection("users").document(uid).get()
        total_vocab = int((user_doc.to_dict() or {}).get("total_words_learned", 0))

        srs = self.srs_service.get_due_queue(uid)

        quiz_docs = list(db.collection("quiz_attempts").where("uid", "==", uid).stream())
        quiz_scores = [float((d.to_dict() or {}).get("accuracy_percent", 0.0)) for d in quiz_docs]
        quiz_avg = round(sum(quiz_scores) / len(quiz_scores), 1) if quiz_scores else 0.0

        pron_docs = list(
            db.collection("pronunciation_results").where("uid", "==", uid).stream()
        )
        pron_scores = [float((d.to_dict() or {}).get("overall_score", 0.0)) for d in pron_docs]
        pron_avg = round(sum(pron_scores) / len(pron_scores), 1) if pron_scores else 0.0

        speaking_docs = list(
            db.collection("speaking_sessions").where("uid", "==", uid).stream()
        )
        consistency = round((challenge.completed_days / 30.0) * 100, 1)

        return ChallengeFinalReport(
            days_completed=challenge.completed_days,
            total_vocabulary_learned=total_vocab,
            vocabulary_retention_percent=srs.retention_percent,
            quiz_average_percent=quiz_avg,
            pronunciation_average_score=pron_avg,
            speaking_sessions_completed=len(speaking_docs),
            consistency_percent=consistency,
            badge_earned=challenge.completion_badge_earned,
            summary=(
                "Congratulations on completing the 30-Day Fluency Challenge!"
                if challenge.completion_badge_earned
                else f"You have completed {challenge.completed_days}/30 days. Complete at least 24 days to earn the 30-Day Fluency Finisher badge."
            ),
        )
