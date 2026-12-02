from .settings import *

AUTH_MODE = 'demo'
ALLOW_EXTERNAL_SEND = False
EMAIL_ENABLED = True
SLACK_ENABLED = True
# Mantém os testes do comportamento anterior; os testes de devolução selecionam return.
REMINDER_TARGET = 'pickup'
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
STATIC_ROOT = None

PRINT_ENABLED = False
