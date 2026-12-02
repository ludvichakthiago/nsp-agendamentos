"""Regras transacionais. Views e worker não alteram estados de reserva diretamente."""
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from .models import Equipment, Reservation, Occupancy, Movement, Audit, User

class Conflict(ValidationError):
    pass

def admin_only(actor):
    if not actor.is_authenticated or not actor.is_active or not actor.is_staff:
        raise PermissionDenied('Acesso exclusivo da equipe de TI.')

def audit(actor, entity, action, changes=None, reason=''):
    Audit.objects.create(actor=actor, entity=entity.__class__.__name__, entity_id=entity.pk,
                         action=action, changes=changes or {}, reason=reason)

def snapshot(reservation):
    return {k: str(getattr(reservation, k)) for k in ('equipment_id', 'user_id', 'purpose', 'usage_location', 'contact_extension', 'accessory_hdmi', 'accessory_mouse', 'accessory_other', 'accessory_details', 'starts_at',
            'ends_at', 'status', 'notes', 'version', 'checked_out_at', 'returned_at')}

def set_accessories(reservation, hdmi, mouse, other, details):
    for field, value in (('accessory_hdmi', hdmi), ('accessory_mouse', mouse), ('accessory_other', other)):
        if value is not None:
            if not isinstance(value, bool):
                raise ValidationError('Selecione acessórios válidos.')
            setattr(reservation, field, value)
    if details is not None:
        if not isinstance(details, str) or len(details) > 500:
            raise ValidationError('Descreva o acessório com até 500 caracteres.')
        reservation.accessory_details = details.strip()
    if not reservation.accessory_other:
        reservation.accessory_details = ''


def set_extension(reservation, value):
    if value is not None:
        if not isinstance(value, str) or len(value.strip()) > 20:
            raise ValidationError('Informe um ramal com até 20 caracteres.')
        reservation.contact_extension = value.strip()


def earliest_pickup(now=None):
    """Primeiro minuto inteiro que atende a antecedência, no relógio do servidor."""
    now = now or timezone.now()
    if settings.MIN_NOTICE_MINUTES == 0:
        # O formulário trabalha em minutos: retirada imediata aceita o minuto atual.
        return now.replace(second=0, microsecond=0)
    minimum = now + timedelta(minutes=settings.MIN_NOTICE_MINUTES)
    if minimum.second or minimum.microsecond:
        minimum = minimum.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return minimum

def period(start, end, allow_past=False):
    if not start or not end or timezone.is_naive(start) or timezone.is_naive(end):
        raise ValidationError('Informe datas e horários válidos no fuso de São Paulo.')
    now = timezone.now()
    threshold = (now.replace(second=0, microsecond=0) if settings.MIN_NOTICE_MINUTES == 0
                 else now + timedelta(minutes=settings.MIN_NOTICE_MINUTES))
    if not allow_past and start < threshold:
        minimum = timezone.localtime(earliest_pickup(now)).strftime('%d/%m/%Y às %H:%M')
        current = timezone.localtime(now).strftime('%H:%M:%S')
        raise ValidationError(f'Escolha a retirada a partir de {minimum} (horário de Brasília). '
                              f'Horário atual do servidor: {current}.')
    if end <= start:
        raise ValidationError('A devolução precisa ser posterior à retirada.')
    if not allow_past and end <= now:
        raise ValidationError('A devolução precisa estar no futuro.')

@transaction.atomic
def free(equipment, start, end, excluding=None):
    Equipment.objects.select_for_update().get(pk=equipment.pk)
    reconcile_equipment_agenda(equipment)
    buffered_end = end + timedelta(minutes=settings.PREPARATION_MINUTES)
    qs = Occupancy.objects.filter(equipment=equipment, active=True, starts_at__lt=buffered_end, ends_at__gt=start)
    if excluding:
        qs = qs.exclude(reservation_id=excluding)
    if qs.exists():
        raise Conflict('Este período já está ocupado. Escolha outro horário ou equipamento.')
    # Um empréstimo atrasado permanece indisponível até a devolução física.
    if Reservation.objects.filter(equipment=equipment, status=Reservation.Status.IN_USE, ends_at__lt=timezone.now()).exclude(pk=excluding).exists():
        raise Conflict('Este equipamento está com devolução em atraso. Consulte a TI antes de reservar.')
    return buffered_end

def own_or_admin(actor, reservation):
    if not actor.is_authenticated or not actor.is_active or (not actor.is_staff and reservation.user_id != actor.pk):
        raise PermissionDenied('Você não tem acesso a esta reserva.')

def editable(actor, reservation, reason):
    own_or_admin(actor, reservation)
    if reservation.status != Reservation.Status.CONFIRMED:
        raise ValidationError('Esta reserva não permite edição ou cancelamento. Consulte a TI para tratar o empréstimo.')
    if actor.is_staff:
        if not reason.strip():
            raise ValidationError('Informe a justificativa administrativa.')
    elif reservation.starts_at <= timezone.now() + timedelta(minutes=settings.EDIT_CUTOFF_MINUTES):
        raise ValidationError('O prazo para editar ou cancelar terminou. Entre em contato com a TI.')

def check_version(reservation, version):
    if reservation.version != version:
        raise Conflict('Esta reserva foi alterada por outra pessoa. Recarregue a página antes de continuar.')

def persist_occupancy(reservation, actor, end):
    Occupancy.objects.update_or_create(reservation=reservation, defaults={
        'equipment': reservation.equipment, 'starts_at': reservation.starts_at,
        'ends_at': end, 'active': True, 'created_by': actor})


def release_returned_occupancy(reservation, now=None):
    """Libera o bloqueio derivado, preservando datas e histórico da reserva."""
    if reservation.status != Reservation.Status.COMPLETED or not reservation.returned_at:
        return False
    occupancy = Occupancy.objects.select_for_update().filter(reservation=reservation, active=True).first()
    if not occupancy:
        return False
    now = now or timezone.now()
    preparation_end = min(occupancy.ends_at,
        reservation.returned_at + timedelta(minutes=settings.PREPARATION_MINUTES))
    if settings.PREPARATION_MINUTES > 0 and preparation_end > max(now, occupancy.starts_at):
        changed = occupancy.ends_at != preparation_end
        occupancy.ends_at = preparation_end
        occupancy.save(update_fields=['ends_at', 'updated_at'])
        return changed
    occupancy.active = False
    occupancy.save(update_fields=['active', 'updated_at'])
    return True


def reconcile_equipment_agenda(equipment):
    """Chamar com lock do equipamento; corrige somente ocupações de estados terminais."""
    changed = Occupancy.objects.filter(equipment=equipment, active=True,
        reservation__status__in=[Reservation.Status.CANCELLED, Reservation.Status.NO_SHOW]).update(active=False)
    completed = Reservation.objects.filter(equipment=equipment, status=Reservation.Status.COMPLETED,
        returned_at__isnull=False, occupancy__active=True)
    for reservation in completed:
        changed += int(release_returned_occupancy(reservation))
    return changed

def conflict_guard(func):
    def guarded(*args, **kwargs):
        try:
            with transaction.atomic():
                return func(*args, **kwargs)
        except IntegrityError as exc:
            constraint = getattr(getattr(exc.__cause__, 'diag', None), 'constraint_name', '')
            if constraint in ('no_equipment_overlap', 'one_physical_loan'):
                raise Conflict('Outro agendamento ou empréstimo ocupou este equipamento. Atualize a disponibilidade.') from None
            raise
    return guarded

@conflict_guard
def create_reservation(actor, equipment_id, start, end, purpose, notes='', user_id=None, reason='', usage_location=None, *, contact_extension=None, accessory_hdmi=None, accessory_mouse=None, accessory_other=None, accessory_details=None):
    if not actor.is_authenticated or not actor.is_active:
        raise PermissionDenied()
    user = actor
    if user_id and int(user_id) != actor.pk:
        admin_only(actor)
        if not reason.strip():
            raise ValidationError('Informe a justificativa para reservar em nome de outra pessoa.')
        user = User.objects.get(pk=user_id, is_active=True)
    if not purpose.strip() or len(purpose) > 2000 or len(notes) > 2000:
        raise ValidationError('Informe a finalidade (até 2.000 caracteres) e revise as observações.')
    if usage_location is not None and (not usage_location.strip() or len(usage_location) > 500):
        raise ValidationError('Informe o local de utilização com até 500 caracteres.')
    equipment = Equipment.objects.select_for_update().get(pk=equipment_id)
    if equipment.status != Equipment.Status.ACTIVE:
        raise ValidationError('Este equipamento está indisponível para novas reservas.')
    period(start, end)
    buffered_end = free(equipment, start, end)
    reservation = Reservation.objects.create(equipment=equipment, user=user, responsible_name=user.display_name,
        department=user.department, purpose=purpose.strip(), usage_location=(usage_location or '').strip(), notes=notes, starts_at=start, ends_at=end,
        last_admin=actor if actor.is_staff else None, change_reason=reason)
    set_extension(reservation, contact_extension)
    set_accessories(reservation, accessory_hdmi, accessory_mouse, accessory_other, accessory_details)
    reservation.save()
    persist_occupancy(reservation, actor, buffered_end)
    audit(actor, reservation, 'created', {'after': snapshot(reservation)}, reason)
    from .notifications import enqueue
    enqueue(reservation, 'confirmed')
    return reservation

@conflict_guard
def edit_reservation(actor, pk, version, start, end, purpose, notes='', reason='', usage_location=None, *, contact_extension=None, accessory_hdmi=None, accessory_mouse=None, accessory_other=None, accessory_details=None):
    reservation = Reservation.objects.select_for_update().select_related('equipment').get(pk=pk)
    Equipment.objects.select_for_update().get(pk=reservation.equipment_id)
    ongoing = reservation.status == Reservation.Status.IN_USE
    if ongoing:
        admin_only(actor)
        if not reason.strip():
            raise ValidationError('Informe a justificativa administrativa.')
        if start != reservation.starts_at or end <= timezone.now():
            raise ValidationError('Empréstimos em uso mantêm a retirada prevista e exigem devolução prevista no futuro.')
    else:
        editable(actor, reservation, reason)
    check_version(reservation, version)
    period(start, end, allow_past=ongoing)
    if not purpose.strip() or len(purpose) > 2000 or len(notes) > 2000:
        raise ValidationError('Informe a finalidade e respeite o limite de 2.000 caracteres.')
    if usage_location is not None and (not usage_location.strip() or len(usage_location) > 500):
        raise ValidationError('Informe o local de utilização com até 500 caracteres.')
    if reservation.equipment.status != Equipment.Status.ACTIVE:
        raise ValidationError('O equipamento está indisponível. Consulte a TI.')
    buffered_end = free(reservation.equipment, start, end, excluding=reservation.pk)
    before = snapshot(reservation)
    reservation.starts_at, reservation.ends_at = start, end
    reservation.purpose, reservation.notes = purpose.strip(), notes
    if usage_location is not None:
        reservation.usage_location = usage_location.strip()
    set_extension(reservation, contact_extension)
    set_accessories(reservation, accessory_hdmi, accessory_mouse, accessory_other, accessory_details)
    reservation.version += 1
    reservation.change_reason = reason
    if actor.is_staff:
        reservation.last_admin = actor
    reservation.save()
    persist_occupancy(reservation, actor, buffered_end)
    audit(actor, reservation, 'edited', {'before': before, 'after': snapshot(reservation)}, reason)
    from .notifications import enqueue
    enqueue(reservation, 'changed')
    return reservation

@transaction.atomic
def cancel_reservation(actor, pk, version, reason):
    reservation = Reservation.objects.select_for_update().get(pk=pk)
    editable(actor, reservation, reason)
    check_version(reservation, version)
    if not reason.strip():
        raise ValidationError('Informe o motivo do cancelamento.')
    before = snapshot(reservation)
    reservation.status = Reservation.Status.CANCELLED
    reservation.change_reason = reason
    reservation.version += 1
    if actor.is_staff:
        reservation.last_admin = actor
    reservation.save()
    Occupancy.objects.filter(reservation=reservation).update(active=False)
    audit(actor, reservation, 'cancelled', {'before': before, 'after': snapshot(reservation)}, reason)
    from .notifications import enqueue
    enqueue(reservation, 'cancelled')
    return reservation

@conflict_guard
def transition(actor, pk, version, action, condition, notes='', reason='', *, print_term=False):
    admin_only(actor)
    reservation = Reservation.objects.select_for_update().get(pk=pk)
    Equipment.objects.select_for_update().get(pk=reservation.equipment_id)
    check_version(reservation, version)
    before = snapshot(reservation)
    now = timezone.now()
    early_checkout = False
    if action == 'checkout':
        if print_term:
            from .printing import validate_printing
            validate_printing()
        if reservation.status != Reservation.Status.CONFIRMED:
            raise ValidationError('Somente reservas confirmadas permitem retirada.')
        if now >= reservation.ends_at:
            raise ValidationError('O período reservado já terminou. Ajuste a devolução prevista antes de registrar a retirada.')
        early_checkout = now < reservation.starts_at
        if early_checkout and not reason.strip():
            raise ValidationError('Informe a justificativa para antecipar a retirada. O início da reserva será ajustado automaticamente.')
        if not condition.strip():
            raise ValidationError('Informe as condições do equipamento na retirada.')
        if reservation.equipment.status != Equipment.Status.ACTIVE:
            raise ValidationError('O equipamento não está ativo para retirada.')
        if Reservation.objects.filter(equipment=reservation.equipment, status=Reservation.Status.IN_USE).exists():
            raise Conflict('Este equipamento ainda não foi devolvido. Registre a devolução física antes de outra retirada.')
        if Occupancy.objects.filter(equipment=reservation.equipment, reservation__isnull=True, active=True,
                                     starts_at__lte=now, ends_at__gt=now).exists():
            raise Conflict('O equipamento está bloqueado para manutenção neste momento.')
        if early_checkout:
            # Valida todo o período antecipado, excluindo somente a própria reserva.
            buffered_end = free(reservation.equipment, now, reservation.ends_at, excluding=reservation.pk)
            reservation.starts_at = now
            persist_occupancy(reservation, actor, buffered_end)
        reservation.status = Reservation.Status.IN_USE
        reservation.checked_out_at = now
    elif action == 'return':
        if reservation.status != Reservation.Status.IN_USE:
            raise ValidationError('Somente empréstimos em uso permitem devolução.')
        if not condition.strip():
            raise ValidationError('Informe as condições do equipamento na devolução.')
        reservation.status = Reservation.Status.COMPLETED
        reservation.returned_at = now
        release_returned_occupancy(reservation, now)
    elif action == 'no_show':
        if reservation.status != Reservation.Status.CONFIRMED or now < reservation.starts_at or not reason.strip():
            raise ValidationError('Não retirada exige reserva confirmada, horário de retirada alcançado e justificativa.')
        reservation.status = Reservation.Status.NO_SHOW
        Occupancy.objects.filter(reservation=reservation).update(active=False)
    else:
        raise ValidationError('Operação inválida.')
    reservation.version += 1
    reservation.last_admin = actor
    reservation.change_reason = reason
    reservation.save()
    if action in ('checkout', 'return'):
        movement = Movement.objects.create(reservation=reservation, actor=actor, kind=action, condition=condition, notes=notes)
        if action == 'checkout':
            from .printing import create_document
            document = create_document(reservation, movement, print_requested=print_term)
            audit(actor, document, 'term_generated', {'print_requested': print_term}, reason)
    from .notifications import invalidate, enqueue, schedule_reminder
    invalidate(reservation)
    if early_checkout:
        enqueue(reservation, 'changed')
    elif action == 'checkout':
        schedule_reminder(reservation)
    changes = {'before': before, 'after': snapshot(reservation)}
    if early_checkout:
        changes['early_checkout'] = True
    audit(actor, reservation, action, changes, reason)
    return reservation

@conflict_guard
def create_maintenance(actor, equipment_id, start, end, reason):
    admin_only(actor)
    if not reason.strip():
        raise ValidationError('Informe o motivo da manutenção.')
    equipment = Equipment.objects.select_for_update().get(pk=equipment_id)
    period(start, end)
    if Reservation.objects.filter(equipment=equipment, status=Reservation.Status.IN_USE).exists():
        raise Conflict('Registre a devolução física antes de bloquear o equipamento.')
    free(equipment, start, end)
    block = Occupancy.objects.create(equipment=equipment, starts_at=start, ends_at=end, reason=reason, created_by=actor)
    audit(actor, block, 'maintenance_created', {'start': start.isoformat(), 'end': end.isoformat()}, reason)
    return block

@transaction.atomic
def release_maintenance(actor, pk, reason):
    admin_only(actor)
    if not reason.strip():
        raise ValidationError('Informe a justificativa para liberar o bloqueio.')
    block = Occupancy.objects.select_for_update().filter(pk=pk, reservation__isnull=True, active=True).first()
    if not block:
        raise Conflict('Este bloqueio já foi liberado. Atualize a página.')
    block.active = False
    block.save()
    audit(actor, block, 'maintenance_released', reason=reason)

@transaction.atomic
def save_equipment(actor, data, pk=None, reason='', revision=''):
    admin_only(actor)
    if not reason.strip():
        raise ValidationError('Informe a justificativa do cadastro ou alteração.')
    equipment = Equipment.objects.select_for_update().get(pk=pk) if pk else Equipment()
    if pk and revision != equipment.updated_at.isoformat():
        raise Conflict('Este equipamento foi alterado. Recarregue o cadastro antes de salvar.')
    fields = ('name', 'asset_tag', 'category', 'description', 'pickup_location', 'status', 'user_notes')
    before = {key: str(getattr(equipment, key)) for key in fields} if pk else {}
    for key in fields:
        setattr(equipment, key, data[key])
    equipment.full_clean()
    equipment.save()
    audit(actor, equipment, 'updated' if pk else 'created', {'before': before, 'after': {k: str(getattr(equipment, k)) for k in fields}}, reason)
    return equipment
