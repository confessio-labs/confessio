from attaching.models import FileNote, PdfRecognition, TextNote
from attaching.services.file_note_service import get_file_note_html
from attaching.services.text_note_service import get_text_note_html_with_header
from attaching.services.upload_file_note_service import get_file_note_public_url
from attaching.workflows.recognize.recognize_image_with_llm import (get_html_from_image, get_prompt,
                                                                    get_llm_model)
from attaching.workflows.recognize.recognize_pdf_with_llm import (get_html_from_pdf,
                                                                  get_pdf_prompt,
                                                                  get_pdf_llm_model)
from core.utils.llm_utils import LLMProvider
from crawling.public_workflow import crawling_get_extracted_v2_html_list
from scheduling.public_service import scheduling_create_pruning
from scheduling.utils.hash_utils import hash_string_to_hex, hash_bytes_to_sha256_hex


def recognize_file_note(file_note: FileNote):
    if file_note.llm_provider is not None:
        print(f'FileNote {file_note.uuid} already recognized with LLM')
        return

    print(f'Recognizing file note {file_note.uuid} with LLM')

    prompt = get_prompt()
    prompt_hash = hash_string_to_hex(prompt)
    llm_provider = LLMProvider.OPENAI
    llm_model = get_llm_model()
    llm_html, llm_error_detail = get_html_from_image(get_file_note_public_url(file_note),
                                                     prompt, llm_provider, llm_model)

    if llm_error_detail:
        file_note.llm_error_detail = llm_error_detail
    else:
        file_note.llm_html = llm_html
    file_note.llm_prompt_hash = prompt_hash
    file_note.llm_provider = llm_provider
    file_note.llm_model = llm_model
    file_note.save()


def recognize_pdf(pdf_url: str, pdf_bytes: bytes) -> str | None:
    pdf_sha256 = hash_bytes_to_sha256_hex(pdf_bytes)

    existing = PdfRecognition.objects.filter(pdf_sha256=pdf_sha256).first()
    if existing is not None and existing.llm_error_detail is None:
        print(f'Pdf {pdf_url} already recognized with LLM')
        return existing.llm_html

    print(f'Recognizing pdf {pdf_url} with LLM, size={len(pdf_bytes)}')

    prompt = get_pdf_prompt()
    prompt_hash = hash_string_to_hex(prompt)
    llm_provider = LLMProvider.OPENAI
    llm_model = get_pdf_llm_model()
    llm_html, llm_error_detail, nb_pages = get_html_from_pdf(pdf_bytes, prompt,
                                                             llm_provider, llm_model)

    # another thread might have recognized the same pdf in the meantime
    pdf_recognition, _ = PdfRecognition.objects.update_or_create(
        pdf_sha256=pdf_sha256,
        defaults={
            'pdf_url': pdf_url,
            'llm_html': llm_html,
            'llm_error_detail': llm_error_detail,
            'prompt_hash': prompt_hash,
            'llm_provider': llm_provider,
            'llm_model': llm_model,
            'pdf_size': len(pdf_bytes),
            'nb_pages': nb_pages,
        },
    )

    return pdf_recognition.llm_html


def extract_file_note(file_note: FileNote):
    extract_html_into_prunings(get_file_note_html(file_note), file_note)


def extract_text_note(text_note: TextNote):
    extract_html_into_prunings(get_text_note_html_with_header(text_note), text_note)


def extract_html_into_prunings(html: str | None, note: FileNote | TextNote):
    extracted_html_list = crawling_get_extracted_v2_html_list(html) or []

    prunings = []
    for extracted_html_item in extracted_html_list:
        prunings.append(scheduling_create_pruning(extracted_html_item))

    note.prunings.clear()
    for pruning in prunings:
        note.prunings.add(pruning)
