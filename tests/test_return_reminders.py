from datetime import timedelta
from io import StringIO
from unittest.mock import patch
from urllib.error import HTTPError
import pytest
from django.core.management import call_command, CommandError
from django.utils import timezone
from core import services
from core.models import Notification, Reservation
from core.notifications import process_one, schedule_reminder, still_valid, render_message, send_slack, DeliveryError


@pytest.fixture
def return_mode(settings):
    settings.REMINDER_TARGET='return'
    return settings


def test_return_reminder_is_one_hour_before_end(return_mode,reservation,dates):
    notifications=reservation.notifications.filter(event='return_reminder')
    assert notifications.count()==2
    assert all(n.due_at==dates[1]-timedelta(hours=1) for n in notifications)
    assert not reservation.notifications.filter(event='reminder').exists()
    body=render_message(reservation,'return_reminder')
    assert 'devolução prevista em uma hora' in body
    assert '000004' in body and reservation.number in body


def test_return_reminder_survives_checkout_and_sends_once(return_mode,admin,reservation,dates):
    return_mode.ALLOW_EXTERNAL_SEND=True
    with patch('django.utils.timezone.now',return_value=dates[0]):
        result=services.transition(admin,reservation.pk,1,'checkout','Bom')
    pending=result.notifications.filter(event='return_reminder',state='pending')
    assert pending.count()==2 and all(n.reservation_version==2 for n in pending)
    assert not result.notifications.filter(event='reminder',state='pending').exists()
    with patch('core.notifications.send_email') as email,patch('core.notifications.send_slack') as slack:
        process_one(dates[1]-timedelta(hours=1))
        process_one(dates[1]-timedelta(hours=1))
        assert not process_one(dates[1]-timedelta(hours=1))
        email.assert_called_once();slack.assert_called_once()


def test_early_checkout_keeps_return_deadline_reminder(return_mode,admin,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]-timedelta(hours=1)):
        result=services.transition(admin,reservation.pk,1,'checkout','Bom',reason='Reunião antecipada')
    pending=result.notifications.filter(event='return_reminder',state='pending')
    assert pending.count()==2 and all(n.due_at==dates[1]-timedelta(hours=1) for n in pending)


def test_return_before_reminder_cancels_it(return_mode,admin,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,reservation.pk,1,'checkout','Bom')
    with patch('django.utils.timezone.now',return_value=dates[0]+timedelta(minutes=15)):
        result=services.transition(admin,reservation.pk,2,'return','Bom')
    assert not result.notifications.filter(event='return_reminder',state='pending').exists()


def test_sync_preserves_already_due_return_reminder(return_mode,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[1]-timedelta(minutes=50)):
        call_command('sync_reminders',stdout=StringIO())
    assert reservation.notifications.filter(event='return_reminder',state='pending').count()==2


def test_cancelled_reservation_cannot_send_return_reminder(return_mode,user,reservation,dates):
    pending=reservation.notifications.filter(event='return_reminder').first()
    result=services.cancel_reservation(user,reservation.pk,1,'Cancelamento')
    assert not still_valid(pending,result,dates[1]-timedelta(hours=1))
    assert not result.notifications.filter(event='return_reminder',state='pending').exists()


def test_return_extension_replaces_old_reminder(return_mode,admin,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,reservation.pk,1,'checkout','Bom')
        result=services.edit_reservation(admin,reservation.pk,2,dates[0],dates[1]+timedelta(hours=2),
            'Prorrogação',reason='Solicitação autorizada')
    pending=result.notifications.filter(event='return_reminder',state='pending')
    assert pending.count()==2
    assert all(n.due_at==dates[1]+timedelta(hours=1) and n.reservation_version==3 for n in pending)


def test_less_than_one_hour_until_return_skips_reminder(return_mode,user,equipment):
    start=timezone.now()+timedelta(minutes=5)
    result=services.create_reservation(user,equipment.pk,start,start+timedelta(minutes=30),'Curto prazo')
    assert result.notifications.filter(event='confirmed').count()==2
    assert not result.notifications.filter(event='return_reminder').exists()


def test_expired_and_completed_return_reminders_are_discarded(return_mode,reservation,dates):
    reminder=reservation.notifications.filter(event='return_reminder').first()
    assert not still_valid(reminder,reservation,dates[1])
    reservation.status='completed'
    assert not still_valid(reminder,reservation,dates[1]-timedelta(hours=1))


def test_sync_migrates_legacy_pickup_reminders_without_confirmations(settings,reservation):
    original_confirmations=reservation.notifications.filter(event='confirmed').count()
    assert reservation.notifications.filter(event='reminder',state='pending').count()==2
    settings.REMINDER_TARGET='return'
    with patch('core.notifications.send_slack') as slack,patch('core.notifications.send_email') as email:
        call_command('sync_reminders',stdout=StringIO())
        call_command('sync_reminders',stdout=StringIO())
        slack.assert_not_called();email.assert_not_called()
    assert reservation.notifications.filter(event='reminder',state='cancelled').count()==2
    assert reservation.notifications.filter(event='return_reminder',state='pending').count()==2
    assert reservation.notifications.filter(event='confirmed').count()==original_confirmations


def test_enable_slack_schedules_existing_loans_without_backfill_confirmations(return_mode,admin,reservation,dates):
    Notification.objects.all().delete()
    return_mode.EMAIL_ENABLED=False;return_mode.SLACK_ENABLED=False
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,reservation.pk,1,'checkout','Bom')
        return_mode.SLACK_ENABLED=True
        call_command('sync_reminders',stdout=StringIO())
    assert Notification.objects.count()==1
    assert Notification.objects.get().event=='return_reminder'
    assert Notification.objects.get().channel=='slack'


def test_check_slack_validates_without_posting(settings):
    settings.SLACK_BOT_TOKEN='ficticio-apenas-mock';settings.SLACK_CHANNEL_ID='canal-ficticio'
    output=StringIO()
    with patch('core.management.commands.check_slack.urlopen') as request:
        request.return_value.__enter__.return_value.read.return_value=b'{"ok":true,"bot_id":"BOT_FICTICIO"}'
        call_command('check_slack',stdout=output)
        assert request.call_args.args[0].full_url=='https://slack.com/api/auth.test'
    assert 'Nenhuma mensagem foi enviada' in output.getvalue()
    assert settings.SLACK_BOT_TOKEN not in output.getvalue()


def test_check_slack_refuses_non_bot_token(settings):
    settings.SLACK_BOT_TOKEN='ficticio-apenas-mock';settings.SLACK_CHANNEL_ID='canal-ficticio'
    with patch('core.management.commands.check_slack.urlopen') as request:
        request.return_value.__enter__.return_value.read.return_value=b'{"ok":true}'
        with pytest.raises(CommandError,match='token de bot'):
            call_command('check_slack',stdout=StringIO())


def test_slack_rate_limit_is_sanitized_and_honors_retry_header(settings,reservation):
    settings.SLACK_BOT_TOKEN='ficticio-apenas-mock';settings.SLACK_CHANNEL_ID='canal-ficticio'
    notification=reservation.notifications.filter(channel='slack',event='confirmed').get()
    error=HTTPError('https://slack.com/api/chat.postMessage',429,'Rate limited',{'Retry-After':'300'},None)
    with patch('core.notifications.urlopen',side_effect=error),pytest.raises(DeliveryError) as raised:
        send_slack(notification,reservation,'Mensagem fictícia')
    assert str(raised.value)=='slack_rate_limited' and raised.value.retry_after==300


def test_retry_after_is_persisted(settings,reservation):
    settings.ALLOW_EXTERNAL_SEND=True
    Notification.objects.exclude(channel='slack',event='confirmed').delete()
    now=timezone.now()
    with patch('core.notifications.send_slack',side_effect=DeliveryError('slack_rate_limited',retry_after=300)):
        process_one(now)
    notification=Notification.objects.get()
    assert notification.state=='pending' and notification.due_at==now+timedelta(seconds=300)
