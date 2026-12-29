from datetime import datetime, timedelta, timezone
from typing import List

from app.core.database import get_db_client
from app.schemas.challenge import AchievementBadge

BADGE_CATALOG = [
    ("first_word", "First Step", "Learn your first English vocabulary word.", 25),
    ("vocab_10", "Word Builder", "Learn 10 vocabulary words.", 50),
    ("streak_3", "Consistent Learner", "Maintain a 3-day learning streak.", 50),
    ("streak_7", "Weekly Champion", "Maintain a 7-day learning streak.", 100),
    ("quiz_master", "Quiz Achiever", "Score 80% or higher on a vocabulary quiz.", 60),
    ("challenge_30", "30-Day Fluency Finisher", "Complete the 30-Day English Fluency Challenge.", 300),
]


class GamificationService:
    """Handles daily streaks, XP, and achievement badge unlocks."""

    def __init__(self) -> None:
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_db_client()
        return self._db

    def record_daily_activity(self, uid: str) -> int:
        """Update daily_streaks and users.current_streak cleanly by UTC date."""
        today = datetime.now(timezone.utc).date()
        yesterday = today - timedelta(days=1)
        today_str = today.isoformat()

        streak_ref = self.db.collection("daily_streaks").document(uid)
        streak_doc = streak_ref.get()
        data = streak_doc.to_dict() if streak_doc.exists else {}
        last_date = data.get("last_active_date")
        current_streak = int(data.get("current_streak", 0))

        if last_date == today_str:
            return current_streak
        if last_date == yesterday.isoformat():
            current_streak += 1
        else:
            current_streak = 1

        longest = max(int(data.get("longest_streak", 0)), current_streak)
        streak_ref.set(
            {
                "uid": uid,
                "current_streak": current_streak,
                "longest_streak": longest,
                "last_active_date": today_str,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self.db.collection("users").document(uid).set(
            {"current_streak": current_streak},
            merge=True,
        )
        return current_streak

    def evaluate_and_unlock_badges(
        self,
        uid: str,
        *,
        latest_quiz_accuracy: float = 0.0,
        challenge_completed: bool = False,
    ) -> List[str]:
        user_doc = self.db.collection("users").document(uid).get()
        user_data = user_doc.to_dict() if user_doc.exists else {}
        words_learned = int(user_data.get("total_words_learned", 0))
        streak = int(user_data.get("current_streak", 0))

        existing_docs = list(
            self.db.collection("achievements").where("uid", "==", uid).stream()
        )
        already_unlocked = {
            (d.to_dict() or {}).get("badge_id") for d in existing_docs
        }

        checks = {
            "first_word": words_learned >= 1,
            "vocab_10": words_learned >= 10,
            "streak_3": streak >= 3,
            "streak_7": streak >= 7,
            "quiz_master": latest_quiz_accuracy >= 80.0,
            "challenge_30": challenge_completed,
        }

        newly_unlocked: List[str] = []
        now = datetime.now(timezone.utc)
        for badge_id, title, _, xp_reward in BADGE_CATALOG:
            if checks.get(badge_id) and badge_id not in already_unlocked:
                self.db.collection("achievements").document(
                    f"{uid}_{badge_id}"
                ).set(
                    {
                        "uid": uid,
                        "badge_id": badge_id,
                        "title": title,
                        "unlocked_at": now,
                    }
                )
                newly_unlocked.append(title)
                cur_xp = int(user_data.get("xp_points", 0))
                user_data["xp_points"] = cur_xp + xp_reward
                self.db.collection("users").document(uid).set(
                    {"xp_points": user_data["xp_points"]},
                    merge=True,
                )
        return newly_unlocked

    def list_badges(self, uid: str) -> List[AchievementBadge]:
        existing_docs = list(
            self.db.collection("achievements").where("uid", "==", uid).stream()
        )
        unlocked_map = {
            (d.to_dict() or {}).get("badge_id"): (d.to_dict() or {}).get("unlocked_at")
            for d in existing_docs
        }
        return [
            AchievementBadge(
                badge_id=bid,
                title=title,
                description=desc,
                xp_reward=xp,
                unlocked=bid in unlocked_map,
                unlocked_at=unlocked_map.get(bid),
            )
            for bid, title, desc, xp in BADGE_CATALOG
        ]
