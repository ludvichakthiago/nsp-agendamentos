import os
import secrets
import subprocess
import sys
from unittest.mock import patch
import pytest
from django.core.exceptions import ImproperlyConfigured
from core.authentication import CorporateBackend
from core.directory import InvalidCredentials

def production_env():
    env=os.environ.copy()
    env.update(APP_ENV='production',AUTH_MODE='ldap',DATABASE_ENGINE='postgresql',HTTPS_ENABLED='true',
        LDAP_SCHEME='ldaps',LDAP_PORT='636',
        SECRET_KEY=secrets.token_urlsafe(64),ALLOWED_HOSTS='reservas.example.invalid',
        LDAP_HOST='ad.example.invalid',LDAP_DOMAIN='example.invalid',LDAP_BASE_DN='DC=example,DC=invalid',
        LDAP_ADMIN_GROUP_DN='CN=Administradores,DC=example,DC=invalid',
        LDAP_BIND_DN='CN=Consulta,DC=example,DC=invalid',LDAP_BIND_PASSWORD='ficticio-somente-validacao')
    return env

@pytest.mark.parametrize('key,value',[('AUTH_MODE','demo'),('DATABASE_ENGINE','sqlite'),('SECRET_KEY',''),('ALLOWED_HOSTS','*'),('LDAP_ADMIN_GROUP_DN','')])
def test_production_refuses_unsafe_configuration(key,value):
    env=production_env();env[key]=value
    result=subprocess.run([sys.executable,'-c','import config.settings'],env=env,capture_output=True,timeout=10)
    assert result.returncode!=0 and b'ImproperlyConfigured' in result.stderr

def test_production_configuration_passes_django_checks():
    result=subprocess.run([sys.executable,'manage.py','check','--deploy','--fail-level','WARNING'],env=production_env(),capture_output=True,timeout=15)
    assert result.returncode==0,result.stderr.decode()

def test_demo_backend_is_unavailable_in_production(settings,db):
    settings.AUTH_MODE='demo';settings.PRODUCTION=True
    with patch('core.authentication.ADDirectory.authenticate',side_effect=InvalidCredentials()):
        assert CorporateBackend().authenticate(None,demo_account='administrador') is None


def test_http_requires_explicit_configuration_and_keeps_production_guards():
    env=production_env();env['HTTPS_ENABLED']='false'
    code='''import config.settings as s
assert not s.DEBUG
assert s.AUTH_MODE == 'ldap'
assert s.DATABASE_ENGINE == 'postgresql'
assert not s.SESSION_COOKIE_SECURE
assert not s.CSRF_COOKIE_SECURE
assert not s.SECURE_SSL_REDIRECT
assert s.SECURE_HSTS_SECONDS == 0
'''
    result=subprocess.run([sys.executable,'-c',code],env=env,capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr.decode()


def test_https_remains_default():
    env=production_env();env.pop('HTTPS_ENABLED',None)
    result=subprocess.run([sys.executable,'-c',
        'import config.settings as s; assert s.SESSION_COOKIE_SECURE and s.CSRF_COOKIE_SECURE and s.SECURE_SSL_REDIRECT'],
        env=env,capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr.decode()


def test_external_environment_file_and_process_precedence(tmp_path):
    config=tmp_path/'hnsp.env'
    config.write_text('APP_URL=http://192.0.2.10:8082\nPREPARATION_MINUTES=15\n',encoding='utf-8')
    env=production_env()
    env['HNSP_ENV_FILE']=str(config)
    env.pop('APP_URL',None)
    env['PREPARATION_MINUTES']='20'
    result=subprocess.run([sys.executable,'-c',
        "import config.settings as s; assert s.APP_URL == 'http://192.0.2.10:8082'; assert s.PREPARATION_MINUTES == 20"],
        env=env,capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr.decode()


@pytest.mark.parametrize('scheme,expected',[('ldap',389),('ldaps',636)])
def test_transport_default_ports(scheme,expected):
    env=production_env();env['LDAP_SCHEME']=scheme;env.pop('LDAP_PORT',None)
    result=subprocess.run([sys.executable,'-c',f'import config.settings as s; assert s.LDAP_PORT == {expected}'],env=env,capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr.decode()


def test_invalid_transport_refuses_startup():
    env=production_env();env['LDAP_SCHEME']='automatic'
    result=subprocess.run([sys.executable,'-c','import config.settings'],env=env,capture_output=True,timeout=10)
    assert result.returncode!=0 and b'ImproperlyConfigured' in result.stderr
