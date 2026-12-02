import ssl
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from uuid import UUID
import pytest
from django.test import override_settings
from django.utils import timezone
from core.directory import ADDirectory, Identity, InvalidCredentials, DirectoryUnavailable
from core.authentication import CorporateBackend
from core.models import User

IDENTITY=Identity('a44ff827-d650-49d9-b1ee-5ed237a97402','pessoa.ficticia','Pessoa Fictícia',
                  'pessoa@example.invalid','TI','CN=Pessoa,DC=example,DC=invalid',True)

@pytest.fixture
def ldap_settings(settings):
    settings.LDAP_SCHEME='ldaps';settings.LDAP_PORT=636
    settings.AUTH_MODE='ldap';settings.LDAP_HOST='ad.example.invalid';settings.LDAP_DOMAIN='example.invalid'
    settings.LDAP_BASE_DN='DC=example,DC=invalid';settings.LDAP_ADMIN_GROUP_DN='CN=Administradores,OU=Grupos,DC=example,DC=invalid'
    settings.LDAP_BIND_DN='CN=Consulta,DC=example,DC=invalid';settings.LDAP_BIND_PASSWORD='ficticio-apenas-mock'
    return settings

def test_valid_ldap_login_maps_server_role(db,ldap_settings):
    with patch('core.authentication.ADDirectory.authenticate',return_value=IDENTITY):
        user=CorporateBackend().authenticate(None,username='pessoa.ficticia',password='ficticia')
    assert user.is_staff and not user.is_superuser
    assert user.ad_id==IDENTITY.stable_id and not user.has_usable_password()

def test_invalid_login_never_creates_user(db,ldap_settings):
    with patch('core.authentication.ADDirectory.authenticate',side_effect=InvalidCredentials()):
        assert CorporateBackend().authenticate(None,username='ficticio',password='ficticia') is None
    assert not User.objects.exists()

def test_ad_outage_never_falls_back_to_demo(db,client,ldap_settings):
    with patch('core.authentication.ADDirectory.authenticate',side_effect=DirectoryUnavailable()):
        response=client.post('/entrar/',{'username':'ficticio','password':'ficticia','demo_account':'administrador'})
    assert response.status_code==503 and not User.objects.exists()
    assert 'ficticia' not in response.content.decode()

def test_regular_identity_cannot_select_admin(db,ldap_settings):
    normal=Identity(**{**IDENTITY.__dict__,'admin':False})
    with patch('core.authentication.ADDirectory.authenticate',return_value=normal):
        user=CorporateBackend().authenticate(None,username='pessoa.ficticia',password='ficticia',is_staff=True,demo_account='administrador')
    assert not user.is_staff

def test_ldaps_certificate_validation(ldap_settings):
    with patch('core.directory.ldap3.Server') as server,patch('core.directory.ldap3.Tls') as tls:
        ADDirectory()._server()
    assert server.call_args.kwargs['use_ssl'] is True
    assert tls.call_args.kwargs['validate']==ssl.CERT_REQUIRED
    assert tls.call_args.kwargs['valid_names']==['ad.example.invalid']


def test_explicit_plain_ldap_uses_no_tls(ldap_settings):
    ldap_settings.LDAP_SCHEME='ldap';ldap_settings.LDAP_PORT=389
    with patch('core.directory.ldap3.Server') as server,patch('core.directory.ldap3.Tls') as tls:
        ADDirectory()._server()
    assert server.call_args.kwargs['use_ssl'] is False
    assert server.call_args.kwargs['port']==389
    assert server.call_args.kwargs['tls'] is None
    tls.assert_not_called()


def test_unknown_transport_is_rejected(ldap_settings):
    ldap_settings.LDAP_SCHEME='automatic'
    with pytest.raises(DirectoryUnavailable):
        ADDirectory()._server()

def test_plain_ldap_url_rejected(ldap_settings):
    ldap_settings.LDAP_HOST='ldap://ad.example.invalid'
    with pytest.raises(DirectoryUnavailable):
        ADDirectory()._server()

def directory_connection(admin=True):
    entry=SimpleNamespace(entry_dn=IDENTITY.dn,entry_attributes_as_dict={
        'objectGUID':[UUID(IDENTITY.stable_id).bytes_le], 'sAMAccountName':[IDENTITY.login],
        'displayName':[IDENTITY.name], 'mail':[IDENTITY.email], 'department':['TI'], 'userAccountControl':[512]})
    conn=MagicMock();conn.bind.return_value=True;conn.result={'result':0}
    def search(*args,**kwargs):
        conn.entries=[entry] if args[0].startswith('DC=') else ([entry] if admin else [])
        return bool(conn.entries)
    conn.search.side_effect=search
    return conn

def test_nested_group_uses_exact_configured_dn(ldap_settings):
    conn=directory_connection()
    with patch('core.directory.ldap3.Connection',return_value=conn):
        result=ADDirectory().authenticate('pessoa.ficticia','ficticia')
    assert result.admin and result.stable_id==IDENTITY.stable_id
    query=conn.search.call_args_list[1].args[1]
    assert 'memberOf:1.2.840.113556.1.4.1941:=' in query
    assert ldap_settings.LDAP_ADMIN_GROUP_DN in query
    conn.unbind.assert_called_once()

def test_similar_group_name_does_not_grant_admin(ldap_settings):
    conn=directory_connection(admin=False)
    with patch('core.directory.ldap3.Connection',return_value=conn):
        assert not ADDirectory().authenticate('pessoa.ficticia','ficticia').admin

def test_direct_membership_configuration(ldap_settings):
    ldap_settings.LDAP_NESTED_GROUPS=False
    conn=directory_connection()
    with patch('core.directory.ldap3.Connection',return_value=conn):
        ADDirectory().authenticate('pessoa.ficticia','ficticia')
    assert conn.search.call_args_list[1].args[1].startswith('(memberOf=')

def test_invalid_bind_is_denied(ldap_settings):
    conn=MagicMock();conn.bind.return_value=False;conn.result={'result':49}
    with patch('core.directory.ldap3.Connection',return_value=conn),pytest.raises(InvalidCredentials):
        ADDirectory().authenticate('pessoa.ficticia','ficticia')


def test_ldaps_failure_does_not_downgrade_to_ldap(ldap_settings):
    with patch('core.directory.ldap3.Server') as server,patch('core.directory.ldap3.Connection',side_effect=OSError('TLS failure')) as connect:
        with pytest.raises(DirectoryUnavailable):
            ADDirectory().authenticate('pessoa.ficticia','ficticia')
    assert server.call_count==1 and server.call_args.kwargs['use_ssl'] is True
    assert connect.call_count==1


def test_plain_ldap_authenticates_and_revalidates_same_identity(ldap_settings):
    ldap_settings.LDAP_SCHEME='ldap';ldap_settings.LDAP_PORT=389
    conn=directory_connection()
    with patch('core.directory.ldap3.Server') as server,patch('core.directory.ldap3.Connection',return_value=conn):
        directory=ADDirectory()
        identity=directory.authenticate('pessoa.ficticia','ficticia')
        refreshed=directory.refresh(identity.stable_id)
    assert identity==refreshed and identity.admin
    assert all(call.kwargs['use_ssl'] is False and call.kwargs['port']==389 for call in server.call_args_list)
    assert conn.unbind.call_count==2


def test_plain_ldap_invalid_password_never_authenticates(ldap_settings):
    ldap_settings.LDAP_SCHEME='ldap';ldap_settings.LDAP_PORT=389
    conn=MagicMock();conn.bind.return_value=False;conn.result={'result':49}
    with patch('core.directory.ldap3.Connection',return_value=conn),pytest.raises(InvalidCredentials):
        ADDirectory().authenticate('pessoa.ficticia','ficticia')
    conn.search.assert_not_called()

def test_directory_network_failure_is_sanitized(ldap_settings):
    with patch('core.directory.ldap3.Connection',side_effect=OSError('Credencial fictícia não deve vazar')),pytest.raises(DirectoryUnavailable) as exc:
        ADDirectory().authenticate('pessoa.ficticia','ficticia')
    assert not str(exc.value)

def test_privileges_are_revalidated(client,user,ldap_settings):
    user.ad_id=IDENTITY.stable_id;user.is_staff=True;user.privilege_checked_at=timezone.now()-timedelta(hours=1);user.save()
    client.force_login(user,backend='core.authentication.CorporateBackend')
    identity=Identity(**{**IDENTITY.__dict__,'admin':False})
    with patch('core.authentication.ADDirectory.refresh',return_value=identity):
        response=client.get('/ti/equipamentos/')
    assert response.status_code==403
    user.refresh_from_db();assert not user.is_staff

def test_revalidation_failure_ends_session(client,user,ldap_settings):
    user.ad_id=IDENTITY.stable_id;user.save()
    client.force_login(user,backend='core.authentication.CorporateBackend')
    with patch('core.authentication.ADDirectory.refresh',side_effect=DirectoryUnavailable()):
        response=client.get('/')
    assert response.status_code==503 and '_auth_user_id' not in client.session

def test_login_throttle_is_persistent(db,client,ldap_settings):
    with patch('core.authentication.ADDirectory.authenticate',side_effect=InvalidCredentials()):
        for _ in range(10):
            assert client.post('/entrar/',{'username':'ficticio','password':'ficticia'}).status_code==401
        assert client.post('/entrar/',{'username':'ficticio','password':'ficticia'}).status_code==429
