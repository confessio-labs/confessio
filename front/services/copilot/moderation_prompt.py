"""Open a moderation in the copilot: find it, find its discussion, pre-fill the first message.

The message is a template per (resource, category) under copilot_prompts/, falling back to a
generic one, so a new moderation type gets a usable message before anyone writes its own.
"""
import re

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.http import Http404
from django.template.loader import select_template

from front.models import CopilotDiscussion
from front.services.moderation_stats_service import MODERATION_CLASS_BY_RESOURCE
from registry.models import ModerationMixin

DEFAULT_PROMPT_TEMPLATE = 'copilot_prompts/default.txt'


def get_moderation(resource: str, moderation_uuid) -> ModerationMixin:
    moderation_class = MODERATION_CLASS_BY_RESOURCE.get(resource)
    if moderation_class is None:
        raise Http404(f'Unknown moderation resource {resource}')
    try:
        return moderation_class.objects.get(uuid=moderation_uuid)
    except (moderation_class.DoesNotExist, ValidationError):
        raise Http404(f'No {resource} moderation {moderation_uuid}')


def get_latest_discussion(moderation: ModerationMixin) -> CopilotDiscussion | None:
    return (CopilotDiscussion.objects
            .filter(moderation_content_type=ContentType.objects.get_for_model(moderation),
                    moderation_uuid=moderation.uuid)
            .order_by('-created_at')
            .first())


def get_prompt_template_names(resource: str, category: str) -> list[str]:
    return [f'copilot_prompts/{resource}/{category}.txt', DEFAULT_PROMPT_TEMPLATE]


def render_moderation_prompt(moderation: ModerationMixin) -> str:
    template = select_template(get_prompt_template_names(moderation.resource,
                                                         moderation.category))
    text = template.render({'moderation': moderation, 'db_table': moderation._meta.db_table})
    # Template tags and stripped HTML leave indentation and runs of blank lines behind.
    text = '\n'.join(line.strip() for line in text.splitlines())
    return re.sub(r'\n{3,}', '\n\n', text).strip()
