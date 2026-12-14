from django.db import transaction
from django.db.models.signals import pre_delete, pre_save, post_save
from django.dispatch import receiver

from attaching.models import FileNote, TextNote
from attaching.public_service import attaching_recognize_and_extract_file_note, \
    attaching_extract_text_note
from registry.models import Website
from scheduling.public_service import scheduling_init_scheduling


@receiver(pre_delete, sender=FileNote)
def file_note_pre_delete(sender, instance, origin, **kwargs):
    if origin and isinstance(origin, Website):
        print(f'FileNote pre_delete signal triggered by {type(origin)}. Ignoring signal.')
        return

    print(f'FileNote pre_delete signal triggered for file note {instance.uuid} {instance.name},'
          f' website {instance.website.name}')
    transaction.on_commit(lambda: scheduling_init_scheduling(instance.website))


@receiver(pre_save, sender=FileNote)
def file_note_pre_save(sender, instance, update_fields=None, **kwargs):
    instance._human_html_changed = False
    instance._censored_at_changed = False
    if update_fields is None:
        # Full save - need to check against DB value
        try:
            old_instance = sender.objects.get(pk=instance.pk)
            if old_instance.human_html != instance.human_html:
                instance._human_html_changed = True
            if old_instance.censored_at != instance.censored_at:
                instance._censored_at_changed = True
        except sender.DoesNotExist:
            # we do not trigger any action on creation
            instance._human_html_changed = False
    else:
        if 'human_html' in update_fields:
            instance._human_html_changed = True
        if 'censored_at' in update_fields:
            instance._censored_at_changed = True


@receiver(post_save, sender=FileNote)
def file_note_post_save(sender, instance, created, update_fields=None, **kwargs):
    if instance._human_html_changed:
        print(f'FileNote post_save signal triggered for file note {instance.uuid},'
              f' website {instance.website.name}')
        transaction.on_commit(lambda: attaching_recognize_and_extract_file_note(instance))
    if instance._censored_at_changed:
        print(f'FileNote censorship changed for file note {instance.uuid},'
              f' website {instance.website.name}')
        transaction.on_commit(lambda: scheduling_init_scheduling(instance.website))


@receiver(pre_delete, sender=TextNote)
def text_note_pre_delete(sender, instance, origin, **kwargs):
    if origin and isinstance(origin, Website):
        print(f'TextNote pre_delete signal triggered by {type(origin)}. Ignoring signal.')
        return

    print(f'TextNote pre_delete signal triggered for text note {instance.uuid},'
          f' website {instance.website.name}')
    transaction.on_commit(lambda: scheduling_init_scheduling(instance.website))


@receiver(pre_save, sender=TextNote)
def text_note_pre_save(sender, instance, update_fields=None, **kwargs):
    instance._content_changed = False
    instance._censored_at_changed = False
    if update_fields is None:
        # Full save - need to check against DB value
        try:
            old_instance = sender.objects.get(pk=instance.pk)
            if old_instance.content != instance.content:
                instance._content_changed = True
            if old_instance.censored_at != instance.censored_at:
                instance._censored_at_changed = True
        except sender.DoesNotExist:
            # we do not trigger any action on creation
            instance._content_changed = False
    else:
        if 'content' in update_fields:
            instance._content_changed = True
        if 'censored_at' in update_fields:
            instance._censored_at_changed = True


@receiver(post_save, sender=TextNote)
def text_note_post_save(sender, instance, created, update_fields=None, **kwargs):
    if instance._content_changed:
        print(f'TextNote post_save signal triggered for text note {instance.uuid},'
              f' website {instance.website.name}')
        transaction.on_commit(lambda: attaching_extract_text_note(instance))
    if instance._censored_at_changed:
        print(f'TextNote censorship changed for text note {instance.uuid},'
              f' website {instance.website.name}')
        transaction.on_commit(lambda: scheduling_init_scheduling(instance.website))
