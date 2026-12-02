from datetime import timedelta
from io import StringIO
from unittest.mock import patch
import pytest
from django.core.management import call_command
from django.utils import timezone
from core.models import Reservation, Occupancy
from core import services


@pytest.mark.parametrize('state',['cancelled','no_show','completed'])
def test_calendar_ignores_stale_terminal_occupancy(client,user,reservation,dates,state):
    Reservation.objects.filter(pk=reservation.pk).update(status=state,returned_at=dates[0] if state=='completed' else None)
    assert reservation.occupancy.active
    client.force_login(user,backend='core.authentication.CorporateBackend')
    result=client.get('/api/disponibilidade/',{'start':dates[0].isoformat(),'end':dates[1].isoformat()})
    assert result.json()['events']==[]
    # GET não modifica dados; a reconciliação é explícita ou ocorre sob lock na confirmação.
    assert Occupancy.objects.get(reservation=reservation).active


@pytest.mark.parametrize('state',['cancelled','no_show','completed'])
def test_new_booking_repairs_ghost_block_under_equipment_lock(user,reservation,dates,state):
    Reservation.objects.filter(pk=reservation.pk).update(status=state,returned_at=dates[0] if state=='completed' else None)
    result=services.create_reservation(user,reservation.equipment_id,*dates,'Reutilização')
    assert result.pk!=reservation.pk and not Occupancy.objects.get(reservation=reservation).active


def test_reconcile_preserves_confirmed_reservations_and_maintenance(admin,reservation,equipment,dates):
    maintenance=services.create_maintenance(admin,equipment.pk,dates[1],dates[1]+timedelta(hours=1),'Conferência')
    call_command('reconcile_agenda',stdout=StringIO())
    assert reservation.occupancy.active
    maintenance.refresh_from_db();assert maintenance.active


def test_completed_preparation_is_shortened_in_api(client,user,reservation,dates,settings):
    settings.PREPARATION_MINUTES=10
    Reservation.objects.filter(pk=reservation.pk).update(status='completed',returned_at=dates[0]+timedelta(minutes=5))
    client.force_login(user,backend='core.authentication.CorporateBackend')
    result=client.get('/api/disponibilidade/',{'start':dates[0].isoformat(),'end':dates[1].isoformat()}).json()
    assert result['events'][0]['title']=='Preparação'
    assert result['events'][0]['start']==timezone.localtime(dates[0]+timedelta(minutes=5)).isoformat()
    assert result['events'][0]['end']==timezone.localtime(dates[0]+timedelta(minutes=15)).isoformat()


def test_expired_uncollected_booking_is_labeled_as_history(client,user,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[1]+timedelta(minutes=1)):
        client.force_login(user,backend='core.authentication.CorporateBackend')
        result=client.get('/api/disponibilidade/',{'start':dates[0].isoformat(),'end':dates[1].isoformat()}).json()
    assert result['events'][0]['kind']=='past' and result['events'][0]['title']=='Período encerrado'


@pytest.mark.django_db(transaction=True)
def test_preview_repairs_stale_return_without_an_outer_transaction(client):
    from core.models import User, Equipment
    user=User.objects.create_user(username='preview.ficticio')
    equipment=Equipment.objects.create(name='Equipamento de teste',asset_tag='PREVIEW-LOCAL',category='Teste',pickup_location='TI')
    now=timezone.now()
    old=Reservation.objects.create(equipment=equipment,user=user,responsible_name='Conta de teste',
        purpose='Anterior',starts_at=now-timedelta(hours=1),ends_at=now+timedelta(hours=1),
        status='completed',returned_at=now-timedelta(minutes=15))
    Occupancy.objects.create(equipment=equipment,reservation=old,starts_at=old.starts_at,ends_at=old.ends_at,created_by=user)
    client.force_login(user,backend='core.authentication.CorporateBackend')
    response=client.post('/reservas/nova/',{'equipment':equipment.pk,'purpose':'Novo uso',
        'contact_extension':'1234','usage_location':'Sala de teste','starts_at':timezone.localtime(now+timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M'),
        'ends_at':timezone.localtime(now+timedelta(minutes=45)).strftime('%Y-%m-%dT%H:%M')})
    assert response.status_code==200 and response.context['preview']
    assert not Occupancy.objects.get(reservation=old).active
