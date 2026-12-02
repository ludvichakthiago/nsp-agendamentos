import os
import hashlib
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(os.getenv('HNSP_ENV_FILE', BASE_DIR / '.env'))

def flag(name, default=False):
    return os.getenv(name, str(default)).lower() in ('1', 'true', 'yes')

APP_ENV = os.getenv('APP_ENV', 'development')
if APP_ENV not in ('development', 'test', 'production'):
    raise ImproperlyConfigured('APP_ENV deve ser development, test ou production.')
PRODUCTION = APP_ENV == 'production'
HTTPS_ENABLED = flag('HTTPS_ENABLED', True)
SECRET_KEY = os.getenv('SECRET_KEY') or ('' if PRODUCTION else 'local-development-only-never-use-in-production')
DEBUG = not PRODUCTION
ALLOWED_HOSTS = [s.strip() for s in os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver').split(',') if s.strip()]
AUTH_MODE = os.getenv('AUTH_MODE', 'ldap')
DATABASE_ENGINE = os.getenv('DATABASE_ENGINE', 'sqlite')
if PRODUCTION and (len(SECRET_KEY) < 50 or AUTH_MODE != 'ldap' or DATABASE_ENGINE != 'postgresql' or '*' in ALLOWED_HOSTS or 'testserver' in ALLOWED_HOSTS):
    raise ImproperlyConfigured('Produção exige SECRET_KEY forte, AUTH_MODE=ldap, PostgreSQL e ALLOWED_HOSTS explícitos.')
if AUTH_MODE not in ('ldap', 'demo'):
    raise ImproperlyConfigured('AUTH_MODE deve ser ldap ou demo.')

INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
                  'django.contrib.messages', 'django.contrib.staticfiles', 'core']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'whitenoise.middleware.WhiteNoiseMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware',
              'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware',
              'django.contrib.auth.middleware.AuthenticationMiddleware', 'core.authentication.PrivilegeMiddleware',
              'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [BASE_DIR / 'templates'],
              'APP_DIRS': True, 'OPTIONS': {'context_processors': ['django.template.context_processors.request',
              'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages', 'core.views.context']}}]
WSGI_APPLICATION = 'config.wsgi.application'
if DATABASE_ENGINE == 'postgresql':
    DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': os.getenv('POSTGRES_DB', 'equipamentos'),
                            'USER': os.getenv('POSTGRES_USER', 'equipamentos'), 'PASSWORD': os.getenv('POSTGRES_PASSWORD', ''),
                            'HOST': os.getenv('POSTGRES_HOST', '127.0.0.1'), 'PORT': os.getenv('POSTGRES_PORT', '5432'),
                            'CONN_MAX_AGE': 60}}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'demo.sqlite3'}}
AUTH_USER_MODEL = 'core.User'
AUTHENTICATION_BACKENDS = ['core.authentication.CorporateBackend']
AUTH_PASSWORD_VALIDATORS = []
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_TZ = True
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATIC_ASSET_VERSION = hashlib.sha256(b''.join(
    path.read_bytes() for path in sorted((BASE_DIR / 'static').rglob('*')) if path.is_file()
)).hexdigest()[:12]
WHITENOISE_USE_FINDERS = DEBUG
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = '/entrar/'
SESSION_COOKIE_AGE = int(os.getenv('SESSION_SECONDS', '28800'))
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = PRODUCTION and HTTPS_ENABLED
CSRF_COOKIE_SECURE = PRODUCTION and HTTPS_ENABLED
SECURE_SSL_REDIRECT = PRODUCTION and HTTPS_ENABLED
SECURE_HSTS_SECONDS = 31536000 if PRODUCTION and HTTPS_ENABLED else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = PRODUCTION and HTTPS_ENABLED
# Domínio exclusivamente interno: não se inscreve na lista pública de preload.
SECURE_HSTS_PRELOAD = False
SILENCED_SYSTEM_CHECKS = ['security.W021']
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
CSRF_TRUSTED_ORIGINS = [s for s in os.getenv('CSRF_TRUSTED_ORIGINS', '').split(',') if s]
# Habilitar apenas atrás de proxy confiável que sobrescreve este cabeçalho.
if flag('TRUST_PROXY_HTTPS'):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
PRIVILEGE_RECHECK_SECONDS = int(os.getenv('PRIVILEGE_RECHECK_SECONDS', '300'))
PREPARATION_MINUTES = int(os.getenv('PREPARATION_MINUTES', '0'))
MIN_NOTICE_MINUTES = int(os.getenv('MIN_NOTICE_MINUTES', '0'))
EDIT_CUTOFF_MINUTES = int(os.getenv('EDIT_CUTOFF_MINUTES', '0'))
if min(PREPARATION_MINUTES, MIN_NOTICE_MINUTES, EDIT_CUTOFF_MINUTES) < 0 or min(SESSION_COOKIE_AGE, PRIVILEGE_RECHECK_SECONDS) <= 0:
    raise ImproperlyConfigured('Intervalos não podem ser negativos; sessão e revalidação devem ser positivos.')
APP_URL = os.getenv('APP_URL', 'http://127.0.0.1:8000').rstrip('/')
LDAP_HOST = os.getenv('LDAP_HOST', '')
LDAP_SCHEME = os.getenv('LDAP_SCHEME', 'ldaps').lower()
if LDAP_SCHEME not in ('ldap', 'ldaps'):
    raise ImproperlyConfigured('LDAP_SCHEME deve ser ldap ou ldaps.')
LDAP_PORT = int(os.getenv('LDAP_PORT') or ('389' if LDAP_SCHEME == 'ldap' else '636'))
if not 1 <= LDAP_PORT <= 65535:
    raise ImproperlyConfigured('LDAP_PORT deve estar entre 1 e 65535.')
LDAP_DOMAIN = os.getenv('LDAP_DOMAIN', '')
LDAP_BASE_DN = os.getenv('LDAP_BASE_DN', '')
LDAP_ADMIN_GROUP_DN = os.getenv('LDAP_ADMIN_GROUP_DN', '')
LDAP_CA_FILE = os.getenv('LDAP_CA_FILE') or None
LDAP_BIND_DN = os.getenv('LDAP_BIND_DN', '')
LDAP_BIND_PASSWORD = os.getenv('LDAP_BIND_PASSWORD', '')
LDAP_NESTED_GROUPS = flag('LDAP_NESTED_GROUPS', True)
EMAIL_ENABLED = flag('EMAIL_ENABLED')
SLACK_ENABLED = flag('SLACK_ENABLED')
ALLOW_EXTERNAL_SEND = flag('ALLOW_EXTERNAL_SEND')
REMINDER_TARGET = os.getenv('REMINDER_TARGET', 'return').lower()
if REMINDER_TARGET not in ('pickup', 'return'):
    raise ImproperlyConfigured('REMINDER_TARGET deve ser pickup ou return.')
SMTP_HOST = os.getenv('SMTP_HOST', '')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USER = os.getenv('SMTP_USER', '')
SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')
SMTP_FROM = os.getenv('SMTP_FROM', '')
SMTP_STARTTLS = flag('SMTP_STARTTLS', True)
SLACK_BOT_TOKEN = os.getenv('SLACK_BOT_TOKEN', '')
SLACK_CHANNEL_ID = os.getenv('SLACK_CHANNEL_ID', '')
NOTIFICATION_MAX_ATTEMPTS = int(os.getenv('NOTIFICATION_MAX_ATTEMPTS', '5'))
NOTIFICATION_LEASE_SECONDS = 120
# Impressão é um canal separado: não depende dos envios SMTP/Slack.
PRINT_ENABLED = flag('PRINT_ENABLED')
PRINT_QUEUE = os.getenv('PRINT_QUEUE', 'informatica').strip()
PRINT_LP_PATH = os.getenv('PRINT_LP_PATH', '/usr/bin/lp')
PRINT_LEASE_SECONDS = 120
TI_PRESENCE_USERS = tuple(name.strip().lower() for name in os.getenv('TI_PRESENCE_USERS',
    'demo.admin1,demo.admin2,demo.admin3,demo.admin4').split(',') if name.strip())
PRESENCE_TIMEOUT_SECONDS = 75
if PRODUCTION and AUTH_MODE == 'ldap' and not all((LDAP_HOST, LDAP_DOMAIN, LDAP_BASE_DN, LDAP_ADMIN_GROUP_DN, LDAP_BIND_DN, LDAP_BIND_PASSWORD)):
    raise ImproperlyConfigured('Preencha a configuração LDAP, incluindo a conta de consulta para revalidação.')
