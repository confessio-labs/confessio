from attaching.models import TextNote
from attaching.public_service import attaching_extract_text_note
from core.management.abstract_command import AbstractCommand


class Command(AbstractCommand):
    help = "Re-extract text notes already having prunings, to add the confession and church header."

    def handle(self, *args, **options):
        text_notes = TextNote.objects.filter(censored_at__isnull=True,
                                             prunings__isnull=False).distinct()
        for text_note in text_notes:
            attaching_extract_text_note(text_note)

        self.success(f'Re-extraction enqueued for {len(text_notes)} text notes')
