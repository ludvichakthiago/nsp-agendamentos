from unittest.mock import patch
import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from core.models import Audit
from core.notifications import DeliveryError
from core.slack_testing import issue_test_token, send_test


@pytest.fixture
def enabled(settings):
    settings.SLACK_ENABLED = True
    settings.ALLOW_EXTERNAL_SEND = True
    settings.SLACK_BOT_TOKEN = 'mock-only'
    settings.SLACK_CHANNEL_ID = 'mock-channel'


def test_manual_route_admin_only(client, user):
    assert client.get('/ti/slack/teste/').status_code == 302
    client.force_login(user, backend='core.authentication.CorporateBackend')
    assert client.get('/ti/slack/teste/').status_code == 403
    assert client.post('/ti/slack/teste/', {}).status_code == 403
    assert 'Teste do Slack' not in client.get('/').content.decode()


def test_get_and_missing_confirmation_never_send(client, admin, enabled):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    with patch('core.slack_testing.send_slack_text') as sender:
        assert client.get('/ti/slack/teste/').status_code == 200
        response = client.post('/ti/slack/teste/', {'message': 'Teste', 'token': issue_test_token(admin)})
        assert response.status_code == 200
        sender.assert_not_called()


def test_confirmed_post_sends_once_and_does_not_store_body(client, admin, enabled):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    data = {'message': 'Mensagem exclusiva de teste', 'token': issue_test_token(admin), 'confirm': 'on'}
    with patch('core.slack_testing.send_slack_text') as sender:
        assert client.post('/ti/slack/teste/', data).status_code == 302
        assert client.post('/ti/slack/teste/', data).status_code == 200
        sender.assert_called_once()
        assert 'TESTE MANUAL' in sender.call_args.args[0]
    record = Audit.objects.get(action='slack_test')
    assert record.changes['result'] == 'sent'
    assert data['message'] not in str(record.changes)


def test_disabled_send_rejected(admin, settings):
    settings.ALLOW_EXTERNAL_SEND = False
    with patch('core.slack_testing.send_slack_text') as sender, pytest.raises(ValidationError):
        send_test(admin, 'Teste', issue_test_token(admin))
    sender.assert_not_called()


def test_token_belongs_to_actor(admin, other, enabled):
    with patch('core.slack_testing.send_slack_text') as sender, pytest.raises(ValidationError):
        send_test(admin, 'Teste', issue_test_token(other))
    sender.assert_not_called()


def test_failure_audited_and_rate_limited(admin, enabled):
    with patch('core.slack_testing.send_slack_text', side_effect=DeliveryError('slack_api_rejected')) as sender:
        assert not send_test(admin, 'Teste', issue_test_token(admin))
        with pytest.raises(ValidationError, match='um minuto'):
            send_test(admin, 'Outro teste', issue_test_token(admin))
        sender.assert_called_once()
    assert Audit.objects.get(action='slack_test').changes['result'] == 'failed'


def test_csrf_protected(admin, enabled):
    client = Client(enforce_csrf_checks=True)
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    assert client.post('/ti/slack/teste/', {'message': 'Teste', 'confirm': 'on', 'token': issue_test_token(admin)}).status_code == 403
