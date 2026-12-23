from attaching.models import FileNote, TextNote
from attaching.public_service import attaching_extract_text_note, \
    attaching_recognize_and_extract_file_note
from attaching.services.file_note_service import get_file_note_html
from attaching.services.text_note_service import get_text_note_html_with_header
from core.management.abstract_command import AbstractCommand
from crawling.public_workflow import crawling_get_extracted_v2_html_list


class Command(AbstractCommand):
    help = "Extract notes without pruning that the current regex extraction now matches."

    def handle(self, *args, **options):
        # Notes with prunings are left alone: current extraction drifted from some of them, and
        # re-extracting would replace human-validated prunings.
        text_notes = TextNote.objects.filter(censored_at__isnull=True, prunings__isnull=True)
        nb_text_notes = 0
        for text_note in text_notes:
            if crawling_get_extracted_v2_html_list(get_text_note_html_with_header(text_note)):
                attaching_extract_text_note(text_note)
                nb_text_notes += 1

        file_notes = FileNote.objects.filter(censored_at__isnull=True, prunings__isnull=True)
        nb_file_notes = 0
        for file_note in file_notes:
            if crawling_get_extracted_v2_html_list(get_file_note_html(file_note)):
                attaching_recognize_and_extract_file_note(file_note)
                nb_file_notes += 1

        self.success(f'Extracted {nb_text_notes}/{len(text_notes)} text notes and '
                     f'{nb_file_notes}/{len(file_notes)} file notes without pruning')
