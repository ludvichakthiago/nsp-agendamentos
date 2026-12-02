from datetime import timedelta
from unittest.mock import patch, MagicMock
import smtplib
import pytest
from django.utils import timezone
from core import services
from core.models import Notification, Reservation
from core.notifications import enqueue, process_one, claim_one, DeliveryError, retry_notification, send_email, send_slack

def test_confirmation_runs_only_after_persist(reservation):
    with patch('core.notifications.send_email') as email,patch('core.notifications.send_slack') as slack:
        assert reservation.pk and reservation.notifications.exists()
        email.assert_not_called();slack.assert_not_called()

def test_reminder_due_exactly_one_hour_before(reservation,dates):
    reminders=reservation.notifications.filter(event='reminder')
    assert reminders.count()==2
    assert all(n.due_at==dates[0]-timedelta(hours=1) for n in reminders)

def test_short_notice_skips_reminder(user,equipment):
    start=timezone.now()+timedelta(minutes=30)
    reservation=services.create_reservation(user,equipment.pk,start,start+timedelta(hours=1),'Curto prazo')
    assert reservation.notifications.filter(event='confirmed').count()==2
    assert not reservation.notifications.filter(event='reminder').exists()

def test_repeated_enqueue_has_unique_keys(reservation):
    enqueue(reservation,'confirmed')
    assert reservation.notifications.count()==4
    assert reservation.notifications.filter(state='pending').count()==4

def test_simulation_does_not_call_providers(reservation):
    with patch('core.notifications.send_email') as email,patch('core.notifications.send_slack') as slack:
        assert process_one()
        email.assert_not_called();slack.assert_not_called()
    assert Notification.objects.filter(state='simulated').count()==1
    assert not Notification.objects.filter(state='sent').exists()

@pytest.mark.parametrize('channel',['email','slack'])
def test_success_is_not_sent_twice(settings,reservation,channel):
    settings.ALLOW_EXTERNAL_SEND=True
    Notification.objects.exclude(channel=channel,event='confirmed').delete()
    with patch(f'core.notifications.send_{channel}') as provider:
        assert process_one()
        assert not process_one()
        provider.assert_called_once()
    assert Notification.objects.get().state=='sent'

@pytest.mark.parametrize('channel',['email','slack'])
def test_temporary_failure_is_persisted_and_retried(settings,reservation,channel):
    settings.ALLOW_EXTERNAL_SEND=True
    Notification.objects.exclude(channel=channel,event='confirmed').delete()
    now=timezone.now()
    with patch(f'core.notifications.send_{channel}',side_effect=DeliveryError('temporary_provider_failure')):
        process_one(now)
    notification=Notification.objects.get()
    assert notification.state=='pending' and notification.attempts==1
    assert notification.due_at>now
    with patch(f'core.notifications.send_{channel}') as provider:
        assert not process_one(now)
        assert process_one(notification.due_at+timedelta(seconds=1))
        provider.assert_called_once()
    notification.refresh_from_db();assert notification.state=='sent' and notification.attempts==2

def test_attempt_limit_and_controlled_admin_retry(settings,admin,reservation):
    settings.ALLOW_EXTERNAL_SEND=True;settings.NOTIFICATION_MAX_ATTEMPTS=1
    Notification.objects.exclude(channel='email',event='confirmed').delete()
    with patch('core.notifications.send_email',side_effect=DeliveryError('smtp_delivery_failed')):
        process_one()
    notification=Notification.objects.get();assert notification.state=='failed'
    retry_notification(admin,notification.pk,'Servidor restabelecido')
    notification.refresh_from_db();assert notification.state=='pending' and notification.attempts==0

def test_rescheduling_invalidates_old_reminder(user,reservation,dates):
    old_ids=list(reservation.notifications.values_list('pk',flat=True))
    start,end=(d+timedelta(days=1) for d in dates)
    services.edit_reservation(user,reservation.pk,1,start,end,'Nova data')
    assert Notification.objects.filter(pk__in=old_ids,state='cancelled').count()==4
    assert Notification.objects.filter(reservation=reservation,event='reminder',state='pending',reservation_version=2,due_at=start-timedelta(hours=1)).count()==2

def test_cancellation_prevents_pending_reminder(user,reservation):
    services.cancel_reservation(user,reservation.pk,1,'Cancelamento fictício')
    assert not reservation.notifications.filter(event='reminder',state='pending').exists()
    assert reservation.notifications.filter(event='cancelled',state='pending').count()==2

def test_reminder_rechecks_status_even_without_invalidation(settings,reservation,dates):
    settings.ALLOW_EXTERNAL_SEND=True
    Notification.objects.exclude(event='reminder').delete()
    Reservation.objects.filter(pk=reservation.pk).update(status='cancelled')
    with patch('core.notifications.send_email') as email,patch('core.notifications.send_slack') as slack:
        process_one(dates[0]-timedelta(minutes=59))
        process_one(dates[0]-timedelta(minutes=59))
        email.assert_not_called();slack.assert_not_called()
    assert Notification.objects.filter(state='cancelled').count()==2

def test_late_reminder_is_discarded(reservation,dates):
    Notification.objects.exclude(event='reminder').delete()
    process_one(dates[0]+timedelta(seconds=1))
    assert Notification.objects.filter(state='cancelled').count()==1

def test_recovery_after_worker_restart(settings,reservation):
    settings.ALLOW_EXTERNAL_SEND=True
    Notification.objects.exclude(channel='email',event='confirmed').delete()
    now=timezone.now()
    pk,token=claim_one(now)
    # Simula processo morto após commit do claim; nenhuma memória local é necessária.
    assert not process_one(now+timedelta(seconds=10))
    with patch('core.notifications.send_email') as provider:
        assert process_one(now+timedelta(seconds=settings.NOTIFICATION_LEASE_SECONDS+1))
        provider.assert_called_once()
    notification=Notification.objects.get(pk=pk)
    assert notification.state=='sent' and notification.attempts==2 and notification.claim_token!=token

def test_claimed_message_is_invalidated_by_cancellation(user,reservation):
    pk,_=claim_one(timezone.now())
    services.cancel_reservation(user,reservation.pk,1,'Cancelada antes do envio')
    assert Notification.objects.get(pk=pk).state=='cancelled'

def test_smtp_mock_uses_tls_and_sanitizes_failure(settings,reservation):
    settings.SMTP_HOST='smtp.example.invalid';settings.SMTP_FROM='portal@example.invalid'
    notification=reservation.notifications.filter(channel='email',event='confirmed').get()
    with patch('core.notifications.smtplib.SMTP') as smtp:
        send_email(notification,reservation,'Mensagem fictícia')
        smtp.return_value.__enter__.return_value.starttls.assert_called_once()
        smtp.return_value.__enter__.return_value.send_message.assert_called_once()
    with patch('core.notifications.smtplib.SMTP',side_effect=smtplib.SMTPException('Resposta que não deve ser registrada')),pytest.raises(DeliveryError) as error:
        send_email(notification,reservation,'Mensagem fictícia')
    assert str(error.value)=='smtp_delivery_failed'

def test_slack_mock_checks_api_acknowledgement(settings,reservation):
    settings.SLACK_BOT_TOKEN='ficticio-apenas-mock';settings.SLACK_CHANNEL_ID='canal-ficticio'
    notification=reservation.notifications.filter(channel='slack',event='confirmed').get()
    with patch('core.notifications.urlopen') as send:
        send.return_value.__enter__.return_value.read.return_value=b'{"ok":false,"error":"not_in_channel"}'
        with pytest.raises(DeliveryError,match='slack_api_rejected'):
            send_slack(notification,reservation,'Mensagem fictícia')
    with patch('core.notifications.urlopen') as send:
        send.return_value.__enter__.return_value.read.return_value=b'{"ok":true}'
        send_slack(notification,reservation,'Mensagem fictícia')
        assert send.call_args.args[0].full_url=='https://slack.com/api/chat.postMessage'
