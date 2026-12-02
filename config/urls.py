from django.urls import path
from django.conf import settings
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from core import views

urlpatterns = [
    path('entrar/', views.sign_in, name='login'), path('sair/', views.sign_out, name='logout'),
    path('', views.dashboard, name='dashboard'), path('reservas/', views.reservations, name='reservations'),
    path('reservas/nova/', views.reservation_form, name='reservation_create'),
    path('reservas/<int:pk>/', views.reservation_detail, name='reservation_detail'),
    path('reservas/<int:pk>/editar/', views.reservation_form, name='reservation_edit'),
    path('ti/reservas/<int:pk>/termo.pdf', views.loan_term_pdf, name='loan_term_pdf'),
    path('ti/reservas/<int:pk>/imprimir-termo/', views.loan_term_print, name='loan_term_print'),
    path('reservas/<int:pk>/operacao/<str:action>/', views.operation, name='operation'),
    path('calendario/', views.calendar, name='calendar'), path('api/disponibilidade/', views.availability, name='availability'),
    path('ti/equipamentos/', views.equipment_list, name='equipment_list'),
    path('ti/equipamentos/novo/', views.equipment_form, name='equipment_create'),
    path('ti/equipamentos/<int:pk>/', views.equipment_form, name='equipment_edit'),
    path('ti/manutencao/', views.maintenance, name='maintenance'),
    path('ti/manutencao/<int:pk>/liberar/', views.maintenance_release, name='maintenance_release'),
    path('ti/notificacoes/', views.notification_list, name='notifications'),
    path('ti/notificacoes/<int:pk>/reprocessar/', views.notification_retry, name='notification_retry'),
    path('ti/auditoria/', views.audit_list, name='audit'),
    path('ti/relatorios/', views.reports, name='reports'),
    path('ti/perfil/', views.profile, name='profile'),
    path('ti/perfil/foto/', views.profile_photo, name='profile_photo'),
    path('ti/perfil/banner/', views.profile_banner, name='profile_banner'),
    path('ti/slack/teste/', views.slack_test, name='slack_test'),
    path('ti/avisos/', views.communications, name='communications'),
    path('ti/presenca/', views.team_presence, name='team_presence'),
    path('ti/equipe/<int:pk>/foto/', views.team_photo, name='team_photo'),
    path('ti/equipe/<int:pk>/banner/', views.team_photo, {'banner': True}, name='team_banner'),
]
if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
