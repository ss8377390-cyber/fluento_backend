import random
import uuid
from datetime import datetime, timezone
from typing import Dict, List

from fastapi import HTTPException, status

from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.quiz import (
    DailyQuizResponse,
    QuizAttemptSummary,
    QuizQuestionFeedback,
    QuizQuestionPublic,
    QuizQuestionStored,
    QuizQuestionType,
    QuizSubmitRequest,
    QuizSubmitResponse,
)
from app.schemas.vocabulary import VocabularyEntry
from app.services.gamification_service import GamificationService
from app.services.srs_service import SRSService


def build_quiz_questions(
    words: List[VocabularyEntry], count: int = 8
) -> List[QuizQuestionStored]:
    """Generate randomized multi-type questions from verified vocabulary entries."""
    if len(words) < 4:
        return []

    sample_words = random.sample(words, min(count, len(words)))
    questions: List[QuizQuestionStored] = []
    q_types = list(QuizQuestionType)

    for idx, target in enumerate(sample_words):
        q_type = q_types[idx % len(q_types)]
        distractors = [w for w in words if w.word_id != target.word_id]
        chosen_distractors = random.sample(distractors, min(3, len(distractors)))
        q_id = f"{target.word_id}_{q_type.value}_{uuid.uuid4().hex[:6]}"

        if q_type == QuizQuestionType.WORD_MEANING:
            options_pool = [target.english_meaning] + [
                d.english_meaning for d in chosen_distractors
            ]
            random.shuffle(options_pool)
            questions.append(
                QuizQuestionStored(
                    question_id=q_id,
                    word_id=target.word_id,
                    question_type=q_type,
                    prompt=f"What does '{target.word}' mean?",
                    options=options_pool,
                    correct_index=options_pool.index(target.english_meaning),
                    explanation=f"'{target.word}' means: {target.english_meaning}",
                    explanation_ta=target.tamil_meaning,
                )
            )
        elif q_type == QuizQuestionType.SYNONYM and target.synonyms:
            correct = target.synonyms[0]
            wrong = [d.word for d in chosen_distractors]
            options_pool = [correct] + wrong
            random.shuffle(options_pool)
            questions.append(
                QuizQuestionStored(
                    question_id=q_id,
                    word_id=target.word_id,
                    question_type=q_type,
                    prompt=f"Choose the closest synonym for '{target.word}':",
                    options=options_pool,
                    correct_index=options_pool.index(correct),
                    explanation=f"'{correct}' is a synonym for '{target.word}'.",
                    explanation_ta=target.tamil_meaning,
                )
            )
        elif q_type == QuizQuestionType.ANTONYM and target.antonyms:
            correct = target.antonyms[0]
            wrong = [d.word for d in chosen_distractors]
            options_pool = [correct] + wrong
            random.shuffle(options_pool)
            questions.append(
                QuizQuestionStored(
                    question_id=q_id,
                    word_id=target.word_id,
                    question_type=q_type,
                    prompt=f"Choose the opposite (antonym) of '{target.word}':",
                    options=options_pool,
                    correct_index=options_pool.index(correct),
                    explanation=f"'{correct}' is the opposite of '{target.word}'.",
                    explanation_ta=target.tamil_meaning,
                )
            )
        elif (
            q_type in (QuizQuestionType.FILL_BLANK, QuizQuestionType.SENTENCE_FORMATION)
            and target.example_sentences
        ):
            sentence = target.example_sentences[0].sentence
            blanked = sentence.replace(target.word, "_____").replace(
                target.word.capitalize(), "_____"
            )
            if "_____" not in blanked:
                blanked = f"Complete with the best word: {target.english_meaning}"
            options_pool = [target.word] + [d.word for d in chosen_distractors]
            random.shuffle(options_pool)
            questions.append(
                QuizQuestionStored(
                    question_id=q_id,
                    word_id=target.word_id,
                    question_type=q_type,
                    prompt=f"Fill in the blank:\n\"{blanked}\"",
                    options=options_pool,
                    correct_index=options_pool.index(target.word),
                    explanation=f"Correct sentence: \"{sentence}\"",
                    explanation_ta=target.tamil_meaning,
                )
            )
        else:
            # Audio-based word identification
            options_pool = [target.word] + [d.word for d in chosen_distractors]
            random.shuffle(options_pool)
            questions.append(
                QuizQuestionStored(
                    question_id=q_id,
                    word_id=target.word_id,
                    question_type=QuizQuestionType.AUDIO_IDENTIFICATION,
                    prompt="Listen to the audio and select the word you hear:",
                    audio_text=target.word,
                    options=options_pool,
                    correct_index=options_pool.index(target.word),
                    explanation=f"The spoken word is '{target.word}' ({target.phonetic}).",
                    explanation_ta=target.tamil_meaning,
                )
            )

    return questions


class QuizService:
    """Manages daily quizzes, server-side grading, retry sets, and history."""

    def __init__(
        self,
        vocab_repo: VocabularyRepository | None = None,
        srs_service: SRSService | None = None,
        gamification: GamificationService | None = None,
    ) -> None:
        self.vocab_repo = vocab_repo or VocabularyRepository()
        self.srs_service = srs_service or SRSService(self.vocab_repo)
        self.gamification = gamification or GamificationService()

    def generate_daily_quiz(self, uid: str) -> DailyQuizResponse:
        all_words = self.vocab_repo.list_all_words()
        stored_questions = build_quiz_questions(all_words, count=8)
        quiz_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        self.vocab_repo.db.collection("quiz_questions").document(quiz_id).set(
            {
                "quiz_id": quiz_id,
                "uid": uid,
                "questions": [q.model_dump() for q in stored_questions],
                "created_at": now,
            }
        )

        public_questions = [
            QuizQuestionPublic(
                question_id=q.question_id,
                word_id=q.word_id,
                question_type=q.question_type,
                prompt=q.prompt,
                audio_text=q.audio_text,
                options=q.options,
            )
            for q in stored_questions
        ]
        return DailyQuizResponse(quiz_id=quiz_id, questions=public_questions)

    def build_retry_quiz(self, uid: str, question_ids: List[str]) -> DailyQuizResponse:
        """Create a retry quiz containing only the user's missed questions."""
        docs = list(
            self.vocab_repo.db.collection("quiz_questions")
            .where("uid", "==", uid)
            .stream()
        )
        found: Dict[str, QuizQuestionStored] = {}
        wanted = set(question_ids)
        for d in docs:
            for q in (d.to_dict() or {}).get("questions", []):
                if q.get("question_id") in wanted:
                    found[q["question_id"]] = QuizQuestionStored(**q)

        if not found:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No missed questions found to retry.",
            )

        retry_id = str(uuid.uuid4())
        stored_list = list(found.values())
        self.vocab_repo.db.collection("quiz_questions").document(retry_id).set(
            {
                "quiz_id": retry_id,
                "uid": uid,
                "questions": [q.model_dump() for q in stored_list],
                "created_at": datetime.now(timezone.utc),
            }
        )
        return DailyQuizResponse(
            quiz_id=retry_id,
            questions=[
                QuizQuestionPublic(
                    question_id=q.question_id,
                    word_id=q.word_id,
                    question_type=q.question_type,
                    prompt=q.prompt,
                    audio_text=q.audio_text,
                    options=q.options,
                )
                for q in stored_list
            ],
        )

    def submit_quiz(self, uid: str, payload: QuizSubmitRequest) -> QuizSubmitResponse:
        doc = (
            self.vocab_repo.db.collection("quiz_questions")
            .document(payload.quiz_id)
            .get()
        )
        if not doc.exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Quiz session not found.",
            )
        data = doc.to_dict() or {}
        if data.get("uid") != uid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this quiz.",
            )

        q_map = {
            q["question_id"]: QuizQuestionStored(**q)
            for q in data.get("questions", [])
        }
        feedback: List[QuizQuestionFeedback] = []
        incorrect_ids: List[str] = []
        score = 0

        for ans in payload.answers:
            q = q_map.get(ans.question_id)
            if q is None:
                continue
            is_correct = ans.selected_index == q.correct_index
            if is_correct:
                score += 1
            else:
                incorrect_ids.append(q.question_id)

            # Update spaced repetition schedule for this word
            try:
                self.srs_service.record_review(
                    uid, q.word_id, quality=4 if is_correct else 1
                )
            except Exception:
                pass

            feedback.append(
                QuizQuestionFeedback(
                    question_id=q.question_id,
                    word_id=q.word_id,
                    prompt=q.prompt,
                    options=q.options,
                    selected_index=ans.selected_index,
                    correct_index=q.correct_index,
                    is_correct=is_correct,
                    explanation=q.explanation,
                    explanation_ta=q.explanation_ta,
                )
            )

        total = len(feedback)
        accuracy = round((score / total) * 100, 1) if total else 0.0
        xp_earned = score * 10 + 10
        attempt_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        self.vocab_repo.db.collection("quiz_attempts").document(attempt_id).set(
            {
                "attempt_id": attempt_id,
                "quiz_id": payload.quiz_id,
                "uid": uid,
                "score": score,
                "total": total,
                "accuracy_percent": accuracy,
                "incorrect_question_ids": incorrect_ids,
                "created_at": now,
            }
        )

        # Update XP, streak & badges
        user_ref = self.vocab_repo.db.collection("users").document(uid)
        user_doc = user_ref.get()
        if user_doc.exists:
            cur_xp = int((user_doc.to_dict() or {}).get("xp_points", 0))
            user_ref.update({"xp_points": cur_xp + xp_earned, "updated_at": now})

        self.gamification.record_daily_activity(uid)
        badges = self.gamification.evaluate_and_unlock_badges(
            uid, latest_quiz_accuracy=accuracy
        )

        return QuizSubmitResponse(
            attempt_id=attempt_id,
            quiz_id=payload.quiz_id,
            score=score,
            total=total,
            accuracy_percent=accuracy,
            xp_earned=xp_earned,
            feedback=feedback,
            incorrect_question_ids=incorrect_ids,
            newly_unlocked_badges=badges,
        )

    def get_history(self, uid: str, limit: int = 20) -> List[QuizAttemptSummary]:
        docs = (
            self.vocab_repo.db.collection("quiz_attempts")
            .where("uid", "==", uid)
            .stream()
        )
        items = [QuizAttemptSummary(**d.to_dict()) for d in docs]
        items.sort(key=lambda a: a.created_at, reverse=True)
        return items[:limit]
