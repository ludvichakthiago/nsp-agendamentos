"""Transactional outbox com leases persistentes e deduplicação por evento/versão/canal."""
import json
import smtplib
import ssl
import uuid
from datetime import timedelta
from email.message import EmailMessage
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from .models import Notification, Reservation

EVENTS = {'confirmed': 'Reserva confirmada', 'changed': 'Reserva alterada',
          'cancelled': 'Reserva cancelada', 'reminder': 'Lembrete: retirada em uma hora',
          'return_reminder': 'Lembrete: devolução prevista em uma hora'}

class DeliveryError(Exception):
    """Apenas código sanitizado, nunca resposta bruta do provedor."""
    def __init__(self, code, retry_after=None):
        super().__init__(code)
        self.retry_after = retry_after

def invalidate(reservation, older_only=False):
    pending = Notification.objects.filter(reservation=reservation, state__in=['pending', 'processing'])
    if older_only:
        pending = pending.filter(reservation_version__lt=reservation.version)
    pending.update(
        state=Notification.State.CANCELLED, lease_until=None)

def enqueue(reservation, event):
    # Chamado dentro da mesma transação da reserva, nunca em on_commit volátil.
    invalidate(reservation, older_only=True)
    now = timezone.now()
    channels = (['email'] if settings.EMAIL_ENABLED else []) + (['slack'] if settings.SLACK_ENABLED else [])
    for channel in channels:
        Notification.objects.get_or_create(dedupe_key=f'{reservation.pk}:{reservation.version}:{event}:{channel}',
            defaults={'reservation': reservation, 'reservation_version': reservation.version,
                      'event': event, 'channel': channel, 'due_at': now})
    schedule_reminder(reservation)


@transaction.atomic
def schedule_reminder(reservation):
    """Reconcilia somente lembretes, sem recriar confirmações antigas."""
    now = timezone.now()
    channels = (['email'] if settings.EMAIL_ENABLED else []) + (['slack'] if settings.SLACK_ENABLED else [])
    eligible, event, target = False, 'reminder', reservation.starts_at
    if settings.REMINDER_TARGET == 'return':
        event, target = 'return_reminder', reservation.ends_at
        eligible = reservation.status in (Reservation.Status.CONFIRMED, Reservation.Status.IN_USE)
    else:
        eligible = reservation.status == Reservation.Status.CONFIRMED
    # Não gera aviso de uma hora retroativo nem dois avisos imediatos consecutivos.
    eligible = eligible and target > now
    keys = [f'{reservation.pk}:{reservation.version}:{event}:{channel}' for channel in channels] if eligible else []
    Notification.objects.filter(reservation=reservation, event__in=['reminder', 'return_reminder'],
        state__in=['pending', 'processing']).exclude(dedupe_key__in=keys).update(
            state=Notification.State.CANCELLED, lease_until=None)
    created = 0
    for channel in channels if eligible and target - now > timedelta(hours=1) else []:
        _, is_new = Notification.objects.get_or_create(dedupe_key=f'{reservation.pk}:{reservation.version}:{event}:{channel}',
            defaults={'reservation': reservation, 'reservation_version': reservation.version,
                      'event': event, 'channel': channel, 'due_at': target - timedelta(hours=1)})
        created += int(is_new)
    return created

def render_message(reservation, event):
    def local(dt):
        return timezone.localtime(dt).strftime('%d/%m/%Y às %H:%M')
    return '\n'.join([EVENTS[event], f'Reserva: {reservation.number}',
        f'Equipamento: {reservation.equipment.name} · patrimônio {reservation.equipment.asset_tag}',
        f'Responsável: {reservation.responsible_name}', f'Retirada: {local(reservation.starts_at)}',
        f'Devolução prevista: {local(reservation.ends_at)}', f'Local: {reservation.equipment.pickup_location}',
        *([f'Ramal: {reservation.contact_extension}'] if reservation.contact_extension else []),
        *([f'Acessórios: {reservation.accessories_display}'] if reservation.accessories_display else []),
        f'{settings.APP_URL}/reservas/{reservation.pk}/'])

def send_email(notification, reservation, body):
    if not settings.SMTP_HOST or not settings.SMTP_FROM:
        raise DeliveryError('smtp_configuration_missing')
    try:
        validate_email(reservation.user.email)
        validate_email(settings.SMTP_FROM)
    except ValidationError:
        raise DeliveryError('email_address_missing_or_invalid') from None
    if settings.PRODUCTION and not settings.SMTP_STARTTLS:
        raise DeliveryError('smtp_tls_required')
    try:
        message = EmailMessage()
        message['Subject'] = f'{EVENTS[notification.event]} · {reservation.number}'
        message['From'] = settings.SMTP_FROM
        message['To'] = reservation.user.email
        message['Message-ID'] = f'<{notification.dedupe_key.replace(":", ".")}@equipamentos.internal>'
        message.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            smtp.ehlo()
            if settings.SMTP_STARTTLS:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError, ValueError):
        raise DeliveryError('smtp_delivery_failed') from None

def send_slack(notification, reservation, body):
    send_slack_text(body, notification.dedupe_key, blocks=render_slack_blocks(reservation, notification.event))


def render_slack_blocks(reservation, event):
    """Layout Slack; dados livres ficam em plain_text, sem menções ou markup."""
    titles = {'confirmed': '✅ Reserva confirmada', 'changed': '📝 Reserva alterada',
              'cancelled': '❌ Reserva cancelada', 'reminder': '⏰ Retirada em uma hora',
              'return_reminder': '⏰ Devolução em uma hora'}
    def plain(text):
        return {'type': 'plain_text', 'text': text, 'emoji': True}
    def date_field(label, date):
        local = timezone.localtime(date).strftime('%d/%m/%Y às %H:%M')
        return {'type': 'mrkdwn', 'text': f'*{label}*\n{local}', 'verbatim': True}
    pickup = date_field('📤 Retirada prevista', reservation.starts_at)
    returning = date_field('📥 Devolução prevista', reservation.ends_at)
    dates = [returning, pickup] if event == 'return_reminder' else [pickup, returning]
    return [
        {'type': 'header', 'text': plain(titles[event])},
        {'type': 'section', 'text': plain(
            f'{reservation.equipment.name} · Patrimônio {reservation.equipment.asset_tag}\nReserva {reservation.number}')},
        {'type': 'section', 'text': plain(f'👤 Responsável\n{reservation.responsible_name}')},
        {'type': 'section', 'fields': dates},
        {'type': 'section', 'text': plain(f'📍 Local de retirada\n{reservation.equipment.pickup_location}')},
        *([{'type': 'section', 'text': plain(f'☎ Ramal\n{reservation.contact_extension}')}] if reservation.contact_extension else []),
        *([{'type': 'section', 'text': plain(f'🎒 Acessórios solicitados\n{reservation.accessories_display}')}] if reservation.accessories_display else []),
        {'type': 'actions', 'elements': [{'type': 'button', 'text': plain('Ver reserva ↗'),
            'style': 'primary', 'action_id': 'view_reservation',
            'url': f'{settings.APP_URL.rstrip("/")}/reservas/{reservation.pk}/'}]},
        {'type': 'context', 'elements': [plain('HNSP · Agendamentos • Horários de Brasília')]},
    ]


def send_slack_text(body, dedupe_key, blocks=None):
    if not settings.SLACK_BOT_TOKEN or not settings.SLACK_CHANNEL_ID:
        raise DeliveryError('slack_configuration_missing')
    # Plain text impede interpretar nomes/equipamentos como marcações do Slack.
    fallback = body.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    payload = {'channel': settings.SLACK_CHANNEL_ID, 'text': fallback, 'mrkdwn': False,
               'parse': 'none', 'link_names': False,
               'blocks': blocks if blocks is not None else [{'type': 'section', 'text': {'type': 'plain_text', 'text': body}}],
               'unfurl_links': False, 'unfurl_media': False,
               'client_msg_id': str(uuid.uuid5(uuid.NAMESPACE_URL, dedupe_key))}
    request = Request('https://slack.com/api/chat.postMessage', data=json.dumps(payload).encode(),
        headers={'Authorization': f'Bearer {settings.SLACK_BOT_TOKEN}', 'Content-Type': 'application/json; charset=utf-8'})
    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read(65536))
        if not result.get('ok'):
            raise DeliveryError('slack_api_rejected')
    except HTTPError as exc:
        if exc.code == 429:
            try:
                delay = max(1, min(int(exc.headers.get('Retry-After', '60')), 3600))
            except (ValueError, TypeError):
                delay = 60
            raise DeliveryError('slack_rate_limited', retry_after=delay) from None
        raise DeliveryError('slack_delivery_failed') from None
    except (URLError, OSError, ValueError):
        raise DeliveryError('slack_delivery_failed') from None

def still_valid(notification, reservation, now):
    if notification.reservation_version != reservation.version:
        return False
    if notification.event == 'cancelled':
        return reservation.status == Reservation.Status.CANCELLED
    if notification.event == 'return_reminder':
        return (settings.REMINDER_TARGET == 'return'
                and reservation.status in (Reservation.Status.CONFIRMED, Reservation.Status.IN_USE)
                and now < reservation.ends_at)
    if notification.event == 'changed' and reservation.status == Reservation.Status.IN_USE:
        return True
    if reservation.status != Reservation.Status.CONFIRMED:
        return False
    if notification.event == 'reminder':
        return settings.REMINDER_TARGET == 'pickup' and now < reservation.starts_at
    return True

@transaction.atomic
def claim_one(now):
    candidates = Notification.objects.filter(
        Q(state=Notification.State.PENDING, due_at__lte=now) |
        Q(state=Notification.State.PROCESSING, lease_until__lte=now)).order_by('due_at', 'pk')
    if connection.features.has_select_for_update_skip_locked:
        candidates = candidates.select_for_update(skip_locked=True)
    else:
        candidates = candidates.select_for_update()
    notification = candidates.first()
    if not notification:
        return None
    if notification.attempts >= settings.NOTIFICATION_MAX_ATTEMPTS:
        notification.state = Notification.State.FAILED
        notification.last_error = 'attempt_limit_or_interrupted_delivery'
        notification.lease_until = None
        notification.save()
        return (notification.pk, None)
    notification.state = Notification.State.PROCESSING
    notification.attempts += 1
    notification.claim_token = uuid.uuid4()
    notification.lease_until = now + timedelta(seconds=settings.NOTIFICATION_LEASE_SECONDS)
    notification.save()
    return notification.pk, notification.claim_token

def process_one(now=None):
    now = now or timezone.now()
    claim = claim_one(now)
    if not claim:
        return False
    pk, token = claim
    if token is None:
        return True
    reference = Notification.objects.only('reservation_id').get(pk=pk)
    # Ordem de locks igual à dos serviços: reserva, depois notificação.
    # Cancelamento/reagendamento não pode passar pela revalidação durante o envio.
    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().select_related('user', 'equipment').get(pk=reference.reservation_id)
        notification = Notification.objects.select_for_update().get(pk=pk)
        if notification.state != Notification.State.PROCESSING or notification.claim_token != token:
            return True
        if not still_valid(notification, reservation, max(now, timezone.now())):
            notification.state = Notification.State.CANCELLED
        elif not settings.ALLOW_EXTERNAL_SEND:
            notification.state = Notification.State.SIMULATED
            notification.last_error = 'external_delivery_disabled'
        else:
            try:
                enabled = settings.EMAIL_ENABLED if notification.channel == 'email' else settings.SLACK_ENABLED
                if not enabled:
                    raise DeliveryError('channel_disabled')
                body = render_message(reservation, notification.event)
                (send_email if notification.channel == 'email' else send_slack)(notification, reservation, body)
                notification.state = Notification.State.SENT
                notification.sent_at = timezone.now()
                notification.last_error = ''
            except DeliveryError as exc:
                notification.last_error = str(exc)
                notification.state = Notification.State.FAILED if notification.attempts >= settings.NOTIFICATION_MAX_ATTEMPTS else Notification.State.PENDING
                delay = max(min(60 * 2 ** notification.attempts, 3600), exc.retry_after or 0)
                notification.due_at = now + timedelta(seconds=delay)
        notification.lease_until = None
        notification.save()
    return True

@transaction.atomic
def retry_notification(actor, pk, reason):
    from .services import admin_only, audit
    admin_only(actor)
    if not reason.strip():
        raise ValidationError('Informe a justificativa para reprocessar.')
    reference = Notification.objects.only('reservation_id').get(pk=pk)
    reservation = Reservation.objects.select_for_update().get(pk=reference.reservation_id)
    notification = Notification.objects.select_for_update().get(pk=pk)
    if notification.state != Notification.State.FAILED:
        raise ValidationError('Somente notificações com falha podem ser reprocessadas.')
    if not still_valid(notification, reservation, timezone.now()):
        raise ValidationError('Esta notificação perdeu a validade e não pode ser reenviada.')
    notification.state = Notification.State.PENDING
    notification.attempts = 0
    notification.due_at = timezone.now()
    notification.save()
    audit(actor, notification, 'retry_requested', reason=reason)
