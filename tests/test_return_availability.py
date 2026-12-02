from datetime import timedelta
from io import StringIO
from unittest.mock import patch
import pytest
from django.core.management import call_command
from core import services
from core.models import Occupancy, Reservation, Movement, Audit


def test_early_return_frees_remaining_period_and_preserves_history(admin,user,reservation,dates,client):
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,reservation.pk,1,'checkout','Bom')
    returned_at=dates[0]+timedelta(minutes=15)
    with patch('django.utils.timezone.now',return_value=returned_at):
        result=services.transition(admin,reservation.pk,2,'return','Bom')
        assert not result.occupancy.active
        assert result.starts_at==dates[0] and result.ends_at==dates[1]
        assert result.returned_at==returned_at and result.status=='completed'
        client.force_login(user,backend='core.authentication.CorporateBackend')
        response=client.get('/api/disponibilidade/',{'start':dates[0].isoformat(),'end':dates[1].isoformat()})
        assert response.json()['events']==[]
        assert response.json()['physical_loans']==[]
        replacement=services.create_reservation(user,result.equipment_id,returned_at,dates[1],'Reuso autorizado')
        assert replacement.pk!=result.pk
    assert Movement.objects.filter(reservation=result).count()==2
    assert Audit.objects.filter(entity='Reservation',entity_id=result.pk,action='return').exists()


def test_open_loan_is_not_released_by_reconciliation(admin,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,reservation.pk,1,'checkout','Bom')
    call_command('reconcile_returns',stdout=StringIO())
    assert Occupancy.objects.get(reservation=reservation).active


def test_reconcile_old_returns_is_idempotent_and_sends_nothing(admin,reservation,dates):
    Reservation.objects.filter(pk=reservation.pk).update(status='completed',returned_at=dates[0])
    with patch('core.notifications.send_slack') as slack,patch('core.notifications.send_email') as email:
        call_command('reconcile_returns',stdout=StringIO())
        call_command('reconcile_returns',stdout=StringIO())
        slack.assert_not_called();email.assert_not_called()
    assert not Occupancy.objects.get(reservation=reservation).active
    reservation.refresh_from_db()
    assert reservation.ends_at==dates[1]


def test_preparation_interval_retained_only_until_actual_return_plus_buffer(admin,reservation,dates,settings):
    settings.PREPARATION_MINUTES=10
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,reservation.pk,1,'checkout','Bom')
    returned=dates[0]+timedelta(minutes=15)
    with patch('django.utils.timezone.now',return_value=returned):
        result=services.transition(admin,reservation.pk,2,'return','Bom')
    assert result.occupancy.active and result.occupancy.ends_at==returned+timedelta(minutes=10)


def test_return_does_not_release_another_reservation(admin,user,reservation,dates):
    later=services.create_reservation(user,reservation.equipment_id,dates[1],dates[1]+timedelta(hours=1),'Próxima')
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,reservation.pk,1,'checkout','Bom')
        services.transition(admin,reservation.pk,2,'return','Bom')
    assert later.occupancy.active


def test_late_return_never_expands_into_existing_future_booking(admin,user,equipment,dates,settings):
    settings.PREPARATION_MINUTES=10
    first=services.create_reservation(user,equipment.pk,*dates,'Primeiro')
    later=services.create_reservation(user,equipment.pk,dates[1]+timedelta(minutes=20),
        dates[1]+timedelta(hours=1),'Próximo')
    with patch('django.utils.timezone.now',return_value=dates[0]):
        services.transition(admin,first.pk,1,'checkout','Bom')
    with patch('django.utils.timezone.now',return_value=dates[1]+timedelta(minutes=15)):
        result=services.transition(admin,first.pk,2,'return','Bom')
    assert not result.occupancy.active and later.occupancy.active
