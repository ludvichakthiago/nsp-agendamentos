"""Teste manual autorizado, sem reserva fictícia ou reenvio automático."""
import uuid
from datetime import timedelta
from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import Audit, User
from .services import admin_only
from .notifications import send_slack_text, DeliveryError


def issue_test_token(actor):
    return signing.dumps({'actor': actor.pk, 'nonce': str(uuid.uuid4())}, salt='slack-manual-test')


@transaction.atomic
def send_test(actor, message, token):
    admin_only(actor)
    if not settings.SLACK_ENABLED or not settings.ALLOW_EXTERNAL_SEND:
        raise ValidationError('O envio ao Slack está desabilitado. Solicite a habilitação no servidor.')
    if not settings.SLACK_BOT_TOKEN or not settings.SLACK_CHANNEL_ID:
        raise ValidationError('A configuração do Slack está incompleta. Confira token e canal no servidor.')
    message = message.strip()
    if not message or len(message) > 1500:
        raise ValidationError('Escreva uma mensagem de até 1.500 caracteres.')
    try:
        data = signing.loads(token, salt='slack-manual-test', max_age=900)
        if data['actor'] != actor.pk:
            raise ValueError
        nonce = str(uuid.UUID(data['nonce']))
    except (signing.BadSignature, ValueError, KeyError, TypeError):
        raise ValidationError('O formulário expirou ou é inválido. Atualize a página e tente novamente.') from None
    # Serializa testes do mesmo administrador e bloqueia duplo clique/repetição.
    User.objects.select_for_update().get(pk=actor.pk)
    attempts = Audit.objects.filter(actor=actor, action='slack_test')
    if attempts.filter(changes__request_id=nonce).exists():
        raise ValidationError('Este teste já foi processado. Atualize a página para iniciar outro.')
    if attempts.filter(created_at__gt=timezone.now()-timedelta(seconds=60)).exists():
        raise ValidationError('Aguarde um minuto entre os testes para evitar mensagens repetidas.')
    record = Audit.objects.create(actor=actor, entity='SlackTest', entity_id=actor.pk,
        action='slack_test', changes={'request_id': nonce, 'result': 'attempted', 'characters': len(message)})
    try:
        send_slack_text(f'TESTE MANUAL · HNSP\nEnviado por: {actor.display_name}\n\n{message}', f'slack-test:{nonce}')
    except DeliveryError as exc:
        record.changes.update(result='failed', error=str(exc))
        record.save(update_fields=['changes'])
        return False
    record.changes['result'] = 'sent'
    record.save(update_fields=['changes'])
    return True
