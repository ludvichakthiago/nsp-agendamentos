from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
import pytest
from PIL import Image
from django.contrib.sessions.models import Session
from django.test import Client
from django.utils import timezone
from core.models import Presence, User
from core.presence import roster


@pytest.fixture
def team(settings, admin, other):
    settings.TI_PRESENCE_USERS = (admin.username, other.username, 'ti.terceiro.ficticio', 'ti.quarto.ficticio')
    other.is_staff = True
    other.save()
    return admin, other


def login(client, account):
    client.force_login(account, backend='core.authentication.CorporateBackend')


def test_absent_accounts_are_offline_without_creation(team):
    count = User.objects.count()
    members = roster()
    assert len(members) == 4 and not any(member['online'] for member in members)
    assert User.objects.count() == count
    assert members[2]['name'] == 'ti.terceiro.ficticio' and members[2]['photo'] is None


def test_heartbeat_uses_own_session_and_expires(client, team):
    admin, other = team
    login(client, admin)
    now = timezone.now()
    with patch('django.utils.timezone.now', return_value=now):
        response = client.post('/ti/presenca/', {'user_id': other.pk, 'online': True})
    assert response.status_code == 200 and response['Cache-Control'] == 'no-store'
    assert response.json()['members'][0]['online'] is True
    assert response.json()['members'][1]['online'] is False
    assert Presence.objects.get().user == admin
    assert client.get('/ti/presenca/').status_code == 405
    with patch('django.utils.timezone.now', return_value=now+timedelta(seconds=121)):
        assert roster()[0]['online'] is False


def test_one_logout_does_not_hide_other_open_session(client, team):
    admin, _ = team
    second = Client()
    login(client, admin)
    login(second, admin)
    client.post('/ti/presenca/')
    second.post('/ti/presenca/')
    assert Presence.objects.count() == 2
    client.post('/sair/')
    assert Presence.objects.count() == 1 and roster()[0]['online']
    second.post('/sair/')
    assert not Presence.objects.exists() and not roster()[0]['online']


def test_expired_session_and_revoked_role_not_online(client, team):
    admin, _ = team
    login(client, admin)
    client.post('/ti/presenca/')
    Session.objects.update(expire_date=timezone.now()-timedelta(seconds=1))
    assert not roster()[0]['online']
    admin.is_staff = False
    admin.save()
    assert roster()[0]['photo'] is None and not roster()[0]['online']


def test_regular_user_cannot_see_presence_photos_or_hub(client, user, team):
    login(client, user)
    assert client.post('/ti/presenca/').status_code == 403
    assert client.get('/ti/avisos/').status_code == 403
    assert client.get(f'/ti/equipe/{team[0].pk}/foto/').status_code == 403
    assert 'data-team-presence' not in client.get('/').content.decode()
    assert not Presence.objects.exists()


def test_heartbeat_csrf_and_auth(team):
    client = Client(enforce_csrf_checks=True)
    login(client, team[0])
    assert client.post('/ti/presenca/').status_code == 403
    anonymous = Client()
    assert anonymous.post('/ti/presenca/').status_code == 302
    assert not Presence.objects.exists()


def test_team_avatar_requires_listed_active_staff(client, team):
    admin, other = team
    image = BytesIO()
    Image.new('RGB', (20, 20)).save(image, 'JPEG')
    other.avatar = image.getvalue()
    other.preferred_name = 'Nome de teste'
    other.save()
    login(client, admin)
    member = roster()[1]
    assert member['name'] == 'Nome de teste' and member['photo']
    response = client.get(member['photo'])
    assert response.status_code == 200 and response['Content-Type'] == 'image/jpeg'
    assert response.content == image.getvalue() and response['Cache-Control'] == 'private, no-store'
    other.is_active = False
    other.save()
    assert client.get(member['photo']).status_code == 404


def test_navigation_and_nested_pages(client, team):
    login(client, team[0])
    body = client.get('/').content.decode()
    sidebar = body.split('<aside')[1].split('</aside>')[0]
    assert 'Central de avisos' in sidebar and 'data-team-presence' in sidebar
    assert 'href="/ti/manutencao/"' not in sidebar
    assert 'href="/ti/notificacoes/"' not in sidebar
    assert 'href="/ti/slack/teste/"' not in sidebar
    assert 'href="/ti/manutencao/"' in client.get('/ti/equipamentos/').content.decode()
    hub = client.get('/ti/avisos/')
    assert hub.status_code == 200
    assert 'href="/ti/notificacoes/"' in hub.content.decode()
    assert 'href="/ti/slack/teste/"' in hub.content.decode()


def test_unknown_admin_can_view_but_does_not_join_roster(client, admin, settings):
    settings.TI_PRESENCE_USERS = ('ti.outro.ficticio',)
    login(client, admin)
    assert client.post('/ti/presenca/').status_code == 200
    assert not Presence.objects.exists()


def test_closing_last_tab_is_offline_without_waiting(client, team):
    from uuid import uuid4
    login(client, team[0])
    tab = str(uuid4())
    assert client.post('/ti/presenca/', {'tab_id': tab}).json()['members'][0]['online']
    assert not client.post('/ti/presenca/', {'tab_id': tab, 'action': 'leave'}).json()['members'][0]['online']
    # Pacote de heartbeat atrasado não reabre uma aba encerrada.
    assert not client.post('/ti/presenca/', {'tab_id': tab}).json()['members'][0]['online']


def test_closing_one_tab_preserves_other_tab_in_same_session(client, team):
    from uuid import uuid4
    login(client, team[0])
    first, second = str(uuid4()), str(uuid4())
    client.post('/ti/presenca/', {'tab_id': first})
    client.post('/ti/presenca/', {'tab_id': second})
    assert client.post('/ti/presenca/', {'tab_id': first, 'action': 'leave'}).json()['members'][0]['online']
    assert not client.post('/ti/presenca/', {'tab_id': second, 'action': 'leave'}).json()['members'][0]['online']
    # Documento reaberto usa novo ID (inclusive restauração pelo histórico).
    assert client.post('/ti/presenca/', {'tab_id': str(uuid4())}).json()['members'][0]['online']


def test_leave_before_first_heartbeat_cannot_resurrect(client, team):
    from uuid import uuid4
    login(client, team[0])
    tab = str(uuid4())
    client.post('/ti/presenca/', {'tab_id': tab, 'action': 'leave'})
    client.post('/ti/presenca/', {'tab_id': tab})
    assert not roster()[0]['online']


def test_network_loss_expires_after_75_seconds(client, team):
    login(client, team[0])
    now = timezone.now()
    with patch('django.utils.timezone.now', return_value=now):
        client.post('/ti/presenca/')
    with patch('django.utils.timezone.now', return_value=now+timedelta(seconds=74)):
        assert roster()[0]['online']
    with patch('django.utils.timezone.now', return_value=now+timedelta(seconds=76)):
        assert not roster()[0]['online']


def test_invalid_tab_request_changes_nothing(client, team):
    login(client, team[0])
    assert client.post('/ti/presenca/', {'tab_id': 'invalid'}).status_code == 400
    assert client.post('/ti/presenca/', {'action': 'invalid'}).status_code == 400
    assert not Presence.objects.exists()


def test_other_session_cannot_close_existing_tab(client, team):
    from uuid import uuid4
    login(client, team[0])
    tab = str(uuid4())
    client.post('/ti/presenca/', {'tab_id': tab})
    second = Client()
    login(second, team[0])
    second.post('/ti/presenca/', {'tab_id': tab, 'action': 'leave'})
    assert roster()[0]['online']


def test_beacon_form_body_accepts_valid_csrf(team):
    from uuid import uuid4
    client = Client(enforce_csrf_checks=True)
    login(client, team[0])
    client.get('/')
    token = client.cookies['csrftoken'].value
    tab = str(uuid4())
    assert client.post('/ti/presenca/', {'tab_id': tab, 'csrfmiddlewaretoken': token}).status_code == 200
    assert not client.post('/ti/presenca/', {'tab_id': tab, 'action': 'leave',
        'csrfmiddlewaretoken': token}).json()['members'][0]['online']
