from uuid import uuid4
import pytest
from core.models import TeamChatMessage

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize('account', ['admin', 'user', None])
def test_removed_chat_endpoint_cannot_read_or_send(client, request, account):
    if account:
        client.force_login(request.getfixturevalue(account), backend='core.authentication.CorporateBackend')
    assert client.get('/ti/chat/').status_code == 404
    assert client.post('/ti/chat/', {'text': 'Nao deve ser enviada', 'client_id': str(uuid4())}).status_code == 404
    assert not TeamChatMessage.objects.exists()


def test_historical_chat_is_preserved_but_not_exposed(client, admin):
    message = TeamChatMessage.objects.create(author=admin, body='Historico ficticio anterior', client_id=uuid4())
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    page = client.get('/').content.decode()
    assert 'data-team-chat' not in page and 'team-chat.js' not in page and 'team-chat.css' not in page
    assert client.get('/ti/chat/').status_code == 404
    assert TeamChatMessage.objects.filter(pk=message.pk).exists()


@pytest.mark.parametrize('account', ['admin', 'user', None])
def test_black_theme_is_only_delivered_to_ti(client, request, account):
    if account:
        client.force_login(request.getfixturevalue(account), backend='core.authentication.CorporateBackend')
    response = client.get('/' if account else '/entrar/')
    page = response.content.decode()
    assert ('ti-dark.css' in page) is (account == 'admin')
    expected = 'ti' if account == 'admin' else 'standard'
    assert f'data-account="{expected}"' in page
