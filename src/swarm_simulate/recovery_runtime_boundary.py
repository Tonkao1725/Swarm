"""Stage 4 value-only bridge; no simulator, task, memory or validation capability."""
from sensor_recovery_guard import DevelopmentRecoveryGuard


class RecoveryBoundary:
    def __init__(self):
        self.guard = DevelopmentRecoveryGuard()

    def decide(self, observation, requested, now_s):
        return self.guard.decide(observation, requested, now_s=now_s)

    def apply(self, result, observation, now_s):
        return self.guard.authorize_application(result, observation, now_s)

    def reset(self, episode_id):
        self.guard.reset(episode_id)
