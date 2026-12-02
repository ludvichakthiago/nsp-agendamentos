from datetime import timedelta
from unittest.mock import patch
import pytest
from django.utils import timezone
from core.models import Equipment, Reservation, Occupancy
from core.equipment_status import with_live_status


def booking(user, equipment, start, end, status='confirmed', **extra):
    return Reservation.objects.create(user=user, equipment=equipment, starts_at=start, ends_at=end,
        status=status, purpose='Finalidade privada', responsible_name='Responsável privado', **extra)


def status(equipment, now):
    return with_live_status(Equipment.objects.filter(pk=equipment.pk), now)[0]


def test_future_current_expired_cancelled_and_returned(user, equipment):
    now = timezone.now()
    item = booking(user, equipment, now+timedelta(hours=1), now+timedelta(hours=2))
    assert status(equipment, now).live_label == 'Disponível'
    assert status(equipment, item.starts_at).live_label == 'Pronto para retirada'
    assert status(equipment, item.ends_at).live_label == 'Disponível'
    for state in ('cancelled', 'no_show', 'completed'):
        item.status = state; item.save()
        assert status(equipment, item.starts_at).live_label == 'Disponível'


def test_in_use_and_return_release(user, equipment):
    now = timezone.now()
    loan = booking(user, equipment, now-timedelta(hours=1), now+timedelta(hours=2), 'in_use')
    current = status(equipment, now)
    assert current.live_label == 'Em uso' and current.available_at == loan.ends_at
    assert not current.live_overdue
    loan.status = 'completed'; loan.returned_at = now; loan.save()
    assert status(equipment, now).live_label == 'Disponível'


def test_forecast_accounts_for_consecutive_bookings_preparation_and_maintenance(user, equipment, settings):
    settings.PREPARATION_MINUTES = 15
    now = timezone.now()
    first_end = now+timedelta(hours=1)
    booking(user, equipment, now-timedelta(hours=1), first_end, 'in_use')
    second = booking(user, equipment, first_end+timedelta(minutes=15), first_end+timedelta(hours=2))
    block = Occupancy.objects.create(equipment=equipment, created_by=user,
        starts_at=second.ends_at+timedelta(minutes=15), ends_at=second.ends_at+timedelta(hours=1), reason='Bloqueio')
    assert status(equipment, now).available_at == block.ends_at
    second.status = 'cancelled'; second.save()
    assert status(equipment, now).available_at == first_end+timedelta(minutes=15)


def test_overdue_keeps_in_use_without_past_availability_date(user, equipment):
    now = timezone.now()
    booking(user, equipment, now-timedelta(hours=2), now-timedelta(hours=1), 'in_use')
    item = status(equipment, now)
    assert item.live_label == 'Em uso' and item.live_overdue and item.available_at is None


def test_maintenance_and_future_maintenance(user, equipment):
    now = timezone.now()
    block = Occupancy.objects.create(equipment=equipment, created_by=user,
        starts_at=now+timedelta(hours=1), ends_at=now+timedelta(hours=2), reason='Manutenção')
    assert status(equipment, now).live_label == 'Disponível'
    assert status(equipment, block.starts_at).live_label == 'Em manutenção'
    block.active = False; block.save()
    assert status(equipment, block.starts_at).live_label == 'Disponível'
    equipment.status = 'maintenance'; equipment.save()
    assert status(equipment, now).live_label == 'Em manutenção'


def test_actual_return_preparation_respects_early_return(user, equipment, settings):
    settings.PREPARATION_MINUTES = 15
    now = timezone.now()
    returned = now-timedelta(minutes=5)
    booking(user, equipment, now-timedelta(hours=1), now+timedelta(hours=2), 'completed', returned_at=returned)
    item = status(equipment, now)
    assert item.live_label == 'Indisponível no momento'
    assert item.available_at == returned+timedelta(minutes=15)
    assert status(equipment, returned+timedelta(minutes=15)).live_label == 'Disponível'


@pytest.mark.parametrize('account', ['user', 'admin'])
def test_dashboard_cards_have_public_status_for_both_profiles(client, request, account, user, equipment):
    actor = request.getfixturevalue(account)
    now = timezone.now()
    loan = booking(user, equipment, now-timedelta(hours=1), now+timedelta(hours=2), 'in_use')
    client.force_login(actor, backend='core.authentication.CorporateBackend')
    body = client.get('/').content.decode()
    card = body.split('aria-label="Equipamentos"')[1].split('</section>')[0]
    assert 'status-in-use' in card and 'Em uso' in card
    assert timezone.localtime(loan.ends_at).strftime('%d/%m/%Y') in card
    assert 'Disponibilidade prevista' in card
    assert 'Responsável privado' not in card and 'Finalidade privada' not in card
    assert 'equipment-card-link' in card  # continua permitindo reservar períodos futuros


def test_card_overdue_message_for_other_user(client, user, other, equipment):
    now = timezone.now()
    booking(user, equipment, now-timedelta(hours=2), now-timedelta(hours=1), 'in_use')
    client.force_login(other, backend='core.authentication.CorporateBackend')
    body = client.get('/').content.decode()
    assert 'Devolução em atraso. Aguardando a TI.' in body


def test_queries_are_batched(user, equipment, django_assert_num_queries):
    now = timezone.now()
    booking(user, equipment, now-timedelta(hours=1), now+timedelta(hours=1), 'in_use')
    Equipment.objects.bulk_create([Equipment(name=f'Equipamento fictício {i}', asset_tag=f'STATUS-{i}', category='Teste') for i in range(10)])
    with django_assert_num_queries(3):
        items = with_live_status(Equipment.objects.all(), now)
        assert len(items) >= 11


@pytest.mark.parametrize('account', ['user', 'admin'])
def test_extension_is_visible_and_saved_for_every_role(client, request, account, equipment, dates):
    actor = request.getfixturevalue(account)
    client.force_login(actor, backend='core.authentication.CorporateBackend')
    response = client.get('/reservas/nova/')
    body = response.content.decode()
    assert 'name="contact_extension"' in body and 'Ramal' in body
    assert body.index('name="contact_extension"') < body.index('Data e Hora da Retirada')
    values = {'equipment':equipment.pk, 'starts_at':timezone.localtime(dates[0]).strftime('%Y-%m-%dT%H:%M'),
        'ends_at':timezone.localtime(dates[1]).strftime('%Y-%m-%dT%H:%M'),
        'purpose':'Teste', 'usage_location':'Sala fictícia', 'contact_extension':'4321', 'reason':'Teste TI'}
    review = client.post('/reservas/nova/', values)
    assert review.context['preview'] and '4321' in review.content.decode()
    assert client.post('/reservas/nova/', {**values, 'confirm':'yes'}).status_code == 302
    assert Reservation.objects.get(user=actor).contact_extension == '4321'
