from django.urls import path

from . import views
from .api import api
from .front_api import api as front_api
from django.contrib.auth import views as auth_views

urlpatterns = [
    # index
    path('', views.home, name='home'),
    path('index', views.index, name='index'),
    path('autocomplete', views.autocomplete, name='autocomplete'),
    path('website_events/<uuid:website_uuid>', views.partial_website_events,
         name='website_events'),
    path('website_churches/<uuid:website_uuid>', views.partial_website_churches,
         name='website_churches'),
    path('website_sources/<uuid:website_uuid>', views.partial_website_sources,
         name='website_sources'),
    path('dioceses', views.dioceses_list, name='dioceses_list'),
    path('diocese/<str:diocese_slug>', views.index, name='diocese_view'),
    path('villes', views.cities_list, name='cities_list'),
    path('ville/<slug:city_slug>', views.index, name='city_view'),
    path('in_area', views.index, name='in_area_view'),
    path('around_me', views.index, {'is_around_me': True}, name='around_me_view'),
    path('paroisse/<uuid:website_uuid>', views.index, name='website_view'),
    path('paroisse/<uuid:website_uuid>/upload_image', views.website_upload_image,
         name='website_upload_image'),
    path('paroisse/<uuid:website_uuid>/add_text_note', views.website_add_text_note,
         name='website_add_text_note'),
    path('paroisse/<uuid:website_uuid>/forbid_page', views.website_forbid_page,
         name='website_forbid_page'),
    path('paroisse/<uuid:website_uuid>/issue/<uuid:issue_uuid>/solved',
         views.website_issue_solved, name='website_issue_solved'),
    path('paroisse/<uuid:website_uuid>/issue/<uuid:issue_uuid>/to_text_note',
         views.website_issue_to_text_note, name='website_issue_to_text_note'),
    path('paroisse/<uuid:website_uuid>/text_note/<uuid:text_note_uuid>/to_issue',
         views.website_text_note_to_issue, name='website_text_note_to_issue'),
    path('paroisse/<uuid:website_uuid>/report/<uuid:report_uuid>/censored',
         views.website_report_censored, name='website_report_censored'),

    # Authentication
    path('accounts/login/', views.UserLoginView.as_view(), name='login'),
    path('accounts/logout/', views.logout_view, name='logout'),
    # path('accounts/register/', views.register, name='register'),
    path('accounts/password-change/', views.UserPasswordChangeView.as_view(),
         name='password_change'),
    path('accounts/password-change-done/', auth_views.PasswordChangeDoneView.as_view(
        template_name='accounts/password_change_done.html'
    ), name='password_change_done'),
    path('accounts/password-reset/', views.UserPasswordResetView.as_view(),
         name='password_reset'),
    path('accounts/password-reset-done/', auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/password_reset_done.html'
    ), name='password_reset_done'),
    path('accounts/password-reset-confirm/<uidb64>/<token>/',
         views.UserPasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('accounts/password-reset-complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/password_reset_complete.html'
    ), name='password_reset_complete'),

    # copilot (admin)
    path('copilot', views.copilot, name='copilot'),
    path('copilot/new', views.copilot_new, name='copilot_new'),
    path('copilot/moderation/<str:resource>/<uuid:moderation_uuid>', views.copilot_moderation,
         name='copilot_moderation'),
    path('copilot/<uuid:discussion_uuid>', views.copilot, name='copilot_view'),
    path('copilot/<uuid:discussion_uuid>/message', views.copilot_message, name='copilot_message'),
    path('copilot/<uuid:discussion_uuid>/approve', views.copilot_approve, name='copilot_approve'),
    path('copilot/<uuid:discussion_uuid>/items', views.copilot_items, name='copilot_items'),

    # messaging (admin)
    path('messaging', views.messaging, name='messaging'),
    path('messaging/new', views.messaging_new, name='messaging_new'),
    path('messaging/<uuid:conversation_uuid>', views.messaging, name='messaging_view'),
    path('messaging/<uuid:conversation_uuid>/message', views.messaging_message,
         name='messaging_message'),
    path('messaging/images/<uuid:image_uuid>', views.messaging_image, name='messaging_image'),

    # stats (admin)
    path('stats', views.stats, name='stats'),

    # moderation
    path('moderate', views.moderation_home, name='moderation_home'),
    path('moderate/issue/<category>/<str:status>',
         views.moderate_issue, name='moderate_next_issue'),
    path('moderate/issue/<category>/<str:status>/<uuid:moderation_uuid>',
         views.moderate_issue, name='moderate_one_issue'),
    path('moderate/approval/<category>/<str:status>',
         views.moderate_approval, name='moderate_next_approval'),
    path('moderate/approval/<category>/<str:status>/<uuid:moderation_uuid>',
         views.moderate_approval, name='moderate_one_approval'),
    path('moderate/conversation/<category>/<str:status>',
         views.moderate_conversation, name='moderate_next_conversation'),
    path('moderate/conversation/<category>/<str:status>/<uuid:moderation_uuid>',
         views.moderate_conversation, name='moderate_one_conversation'),

    # contact
    path('contact', views.contact, name='contact'),
    path('contact/<message>', views.contact, name='contact_success'),
    path('contact/<message>/<email>/<path:name_text>/'
         '<path:message_subject>/<path:message_text>', views.contact,
         name='contact_failure'),
    path('about', views.about, name='about'),

    # webhooks
    path('webhooks/mail_received', views.mail_received_webhook, name='mail_received_webhook'),
    path('webhooks/mail_events', views.MailEventWebhookView.as_view(),
         name='mail_events_webhook'),

    # api
    path("api/", api.urls),
    path("front/api/", front_api.urls),
]
