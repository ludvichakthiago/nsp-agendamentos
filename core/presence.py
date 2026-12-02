"""Presença aproximada por sessão; nenhum usuário é criado ou promovido aqui."""
from datetime import timedelta
import uuid
from django.core.exceptions import ValidationError
from django.contrib.sessions.models import Session
from django.db import transaction
from django.conf import settings
from django.db.models.functions import Lower
from django.urls import reverse
from django.utils import timezone
from .models import User, Presence


def roster():
    now = timezone.now()
    names = settings.TI_PRESENCE_USERS
    users = User.objects.annotate(normalized_login=Lower('username')).filter(
        normalized_login__in=names, is_staff=True, is_active=True)
    accounts = {user.username.lower(): user for user in users}
    online_ids = set(Presence.objects.filter(user__in=users, is_open=True,
        last_seen_at__gte=now-timedelta(seconds=settings.PRESENCE_TIMEOUT_SECONDS),
        session__expire_date__gt=now).values_list('user_id', flat=True))
    return [{'username': name, 'name': accounts[name].display_name if name in accounts else name,
        'email': accounts[name].email if name in accounts else '',
        'department': accounts[name].department if name in accounts else '',
        'banner': (reverse('team_banner', args=[accounts[name].pk]) + '?v=' + accounts[name].banner_version
                   if name in accounts and accounts[name].banner else None),
        'online': name in accounts and accounts[name].pk in online_ids,
        'photo': (reverse('team_photo', args=[accounts[name].pk]) + '?v=' + accounts[name].avatar_version
                  if name in accounts and accounts[name].avatar else None)} for name in names]


@transaction.atomic
def heartbeat(request):
    try:
        tab_id = uuid.UUID(request.POST.get('tab_id') or str(uuid.UUID(int=0)))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError('Identificação da aba inválida. Atualize a página.') from None
    action = request.POST.get('action', 'heartbeat')
    if action not in ('heartbeat', 'leave'):
        raise ValidationError('Operação de presença inválida.')
    if request.user.username.lower() in settings.TI_PRESENCE_USERS:
        now = timezone.now()
        # Serializa abas da própria sessão. Nunca aceita usuário/sessão do navegador.
        session = Session.objects.select_for_update().filter(
            session_key=request.session.session_key, expire_date__gt=now).first()
        if not session:
            return
        presence, _ = Presence.objects.get_or_create(session=session, tab_id=tab_id,
            defaults={'user': request.user, 'last_seen_at': now, 'is_open': action != 'leave'})
        if action == 'leave':
            presence.is_open = False
        # Uma requisição atrasada não reabre documento já encerrado.
        if presence.is_open or action == 'leave':
            presence.last_seen_at = now
            presence.save(update_fields=['is_open', 'last_seen_at'])
