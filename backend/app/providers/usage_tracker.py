"""Per-provider credit budget with alerts at 70/85/100%. Default budget is zero: nothing runs until set."""
from collections import defaultdict

ALERT_LEVELS = (70, 85, 100)


class UsageTracker:
    def __init__(self, monthly_budget: int = 0):
        self.monthly_budget = monthly_budget
        self._used = defaultdict(int)  # provider -> credits used this period

    def used(self, provider: str = "apollo") -> int:
        return self._used[provider]

    def remaining(self, provider: str = "apollo") -> int:
        return max(self.monthly_budget - self._used[provider], 0)

    def can_spend(self, credits: int, provider: str = "apollo") -> bool:
        # Block once the budget is exhausted, even for zero-credit calls.
        return self.monthly_budget > 0 and self.remaining(provider) > 0 and credits <= self.remaining(provider)

    def record(self, provider: str, operation: str, credits: int) -> None:
        self._used[provider] += credits

    def alerts(self, provider: str = "apollo") -> list:
        if self.monthly_budget <= 0:
            return []
        pct = self._used[provider] * 100 / self.monthly_budget
        return [lvl for lvl in ALERT_LEVELS if pct >= lvl]
