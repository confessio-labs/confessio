from django.contrib.auth.models import User

from core.models.base_models import BaseUserReport
from front.models import Conversation
from registry.models.base_moderation_models import ModerationStatus


def validate_pending_moderations(moderated: BaseUserReport | Conversation, user: User):
    for moderation in moderated.moderations.exclude(status=ModerationStatus.VALIDATED):
        moderation.validate(user)
