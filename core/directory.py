"""Adapter AD com LDAP ou LDAPS explícito, sem fallback entre transportes."""
import re
import ssl
from dataclasses import dataclass
from uuid import UUID
import ldap3
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars
from django.conf import settings

class DirectoryUnavailable(Exception):
    pass

class InvalidCredentials(Exception):
    pass

@dataclass(frozen=True)
class Identity:
    stable_id: str
    login: str
    name: str
    email: str
    department: str
    dn: str
    admin: bool

class ADDirectory:
    def _server(self):
        if not all((settings.LDAP_HOST, settings.LDAP_DOMAIN, settings.LDAP_BASE_DN, settings.LDAP_ADMIN_GROUP_DN)):
            raise DirectoryUnavailable()
        # O transporte vem de LDAP_SCHEME, não de uma URL inserida no host.
        host = settings.LDAP_HOST
        if '://' in host or '/' in host:
            raise DirectoryUnavailable()
        if settings.LDAP_SCHEME not in ('ldap', 'ldaps'):
            raise DirectoryUnavailable()
        use_ssl = settings.LDAP_SCHEME == 'ldaps'
        tls = None
        if use_ssl:
            tls = ldap3.Tls(validate=ssl.CERT_REQUIRED, ca_certs_file=settings.LDAP_CA_FILE,
                            valid_names=[host], version=ssl.PROTOCOL_TLS_CLIENT)
        return ldap3.Server(host, port=settings.LDAP_PORT, use_ssl=use_ssl, tls=tls,
                            connect_timeout=5, get_info=ldap3.NONE)

    def _connect(self, user, password):
        conn = ldap3.Connection(self._server(), user=user, password=password, receive_timeout=8,
                                auto_referrals=False, raise_exceptions=False)
        try:
            if not conn.bind():
                if conn.result.get('result') == 49:
                    raise InvalidCredentials()
                raise DirectoryUnavailable()
            return conn
        except LDAPException:
            conn.unbind()
            raise DirectoryUnavailable() from None
        except (InvalidCredentials, DirectoryUnavailable):
            conn.unbind()
            raise

    def _identity(self, conn, query):
        fields = ['objectGUID', 'sAMAccountName', 'displayName', 'mail', 'department', 'userAccountControl']
        ok = conn.search(settings.LDAP_BASE_DN, f'(&(objectCategory=person)(objectClass=user){query})',
                         attributes=fields, size_limit=2)
        if conn.result.get('result') != 0:
            raise DirectoryUnavailable()
        if not ok or len(conn.entries) != 1:
            raise InvalidCredentials()
        entry = conn.entries[0]
        data = entry.entry_attributes_as_dict
        def value(key, default=''):
            values = data.get(key, [])
            return values[0] if values else default
        if int(value('userAccountControl', 0)) & 2:
            raise InvalidCredentials()
        guid = value('objectGUID')
        if not guid:
            raise InvalidCredentials()
        stable_id = str(UUID(bytes_le=guid)) if isinstance(guid, bytes) else str(UUID(str(guid).strip('{}')))
        dn = entry.entry_dn
        group = escape_filter_chars(settings.LDAP_ADMIN_GROUP_DN)
        attribute = 'memberOf:1.2.840.113556.1.4.1941:' if settings.LDAP_NESTED_GROUPS else 'memberOf'
        conn.search(dn, f'({attribute}={group})', search_scope=ldap3.BASE, attributes=['objectGUID'])
        if conn.result.get('result') != 0:
            raise DirectoryUnavailable()
        admin = bool(conn.entries)
        return Identity(stable_id, str(value('sAMAccountName')), str(value('displayName')),
                        str(value('mail')), str(value('department')), dn, admin)

    def authenticate(self, login, password):
        if not re.fullmatch(r'[\w.\-]{1,100}', login or '', flags=re.ASCII) or not password:
            raise InvalidCredentials()
        conn = None
        try:
            conn = self._connect(f'{login}@{settings.LDAP_DOMAIN}', password)
            return self._identity(conn, f'(sAMAccountName={escape_filter_chars(login)})')
        except (LDAPException, OSError, ValueError):
            raise DirectoryUnavailable() from None
        finally:
            if conn:
                conn.unbind()

    def refresh(self, stable_id):
        if not settings.LDAP_BIND_DN or not settings.LDAP_BIND_PASSWORD:
            raise DirectoryUnavailable()
        conn = None
        try:
            conn = self._connect(settings.LDAP_BIND_DN, settings.LDAP_BIND_PASSWORD)
            guid = ''.join(f'\\{b:02x}' for b in UUID(stable_id).bytes_le)
            return self._identity(conn, f'(objectGUID={guid})')
        except (LDAPException, OSError, ValueError, InvalidCredentials):
            raise DirectoryUnavailable() from None
        finally:
            if conn:
                conn.unbind()
