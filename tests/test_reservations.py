from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
import pytest
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import connection, connections, IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from core import services as s
from core.models import Reservation, Occupancy, Equipment, Audit, Notification, Movement, User

def test_initial_assets_preserve_leading_zero(db):
    assert set(Equipment.objects.values_list('asset_tag', flat=True)) >= {'1001','1002','1003','000004'}
    assert Equipment.objects.get(asset_tag='000004').name == 'Projetor Exemplo'

def test_confirmation_creates_occupancy_audit_and_outbox(reservation):
    assert reservation.status == 'confirmed'
    assert reservation.occupancy.active
    assert Audit.objects.filter(entity_id=reservation.pk, action='created').exists()
    assert reservation.notifications.filter(event='confirmed').count() == 2

@pytest.mark.parametrize('offset,length', [(-1,2),(0,0),(1,-1)])
def test_invalid_period(user,equipment,offset,length):
    start = timezone.now()+timedelta(hours=offset)
    with pytest.raises(ValidationError):
        s.create_reservation(user,equipment.pk,start,start+timedelta(hours=length),'Teste')

def test_current_minute_is_allowed_but_previous_minute_is_rejected(settings):
    settings.MIN_NOTICE_MINUTES=0
    now=datetime(2026,11,3,19,37,30,tzinfo=dt_timezone.utc)
    start=now.replace(second=0)
    with patch('django.utils.timezone.now',return_value=now):
        s.period(start,start+timedelta(hours=1))
        with pytest.raises(ValidationError) as error:
            s.period(start-timedelta(minutes=1),start+timedelta(hours=1))
        assert '03/11/2026 às 16:37' in str(error.value)
        assert '16:37:30' in str(error.value)
        s.period(now.replace(minute=38,second=0),now+timedelta(hours=1))

def test_notice_minimum_rounds_to_a_selectable_minute(settings):
    settings.MIN_NOTICE_MINUTES=15
    now=datetime(2026,11,3,19,37,30,tzinfo=dt_timezone.utc)
    assert s.earliest_pickup(now)==datetime(2026,11,3,19,53,tzinfo=dt_timezone.utc)
    with patch('django.utils.timezone.now',return_value=now):
        with pytest.raises(ValidationError):
            s.period(now.replace(minute=52,second=0),now+timedelta(hours=1))
        s.period(now.replace(minute=53,second=0),now+timedelta(hours=1))

def test_immediate_reservation_is_persisted_and_still_blocks_conflicts(settings,user,equipment):
    settings.MIN_NOTICE_MINUTES=0
    now=datetime(2026,11,3,19,37,59,tzinfo=dt_timezone.utc)
    start=now.replace(second=0)
    end=start+timedelta(hours=1)
    with patch('django.utils.timezone.now',return_value=now):
        reservation=s.create_reservation(user,equipment.pk,start,end,'Retirada imediata')
        assert reservation.starts_at==start
        with pytest.raises(s.Conflict):
            s.create_reservation(user,equipment.pk,start,end,'Conflito imediato')

def test_immediate_reservation_cannot_end_in_past(settings):
    settings.MIN_NOTICE_MINUTES=0
    now=datetime(2026,11,3,19,37,59,tzinfo=dt_timezone.utc)
    with patch('django.utils.timezone.now',return_value=now),pytest.raises(ValidationError):
        s.period(now.replace(second=0),now.replace(second=30))

@pytest.mark.parametrize('left,right', [(0,1),(-1,1),(1,3),(-1,3)])
def test_overlap_is_rejected(reservation, user, dates, left, right):
    start,_ = dates
    with pytest.raises(s.Conflict):
        s.create_reservation(user,reservation.equipment_id,start+timedelta(hours=left),start+timedelta(hours=right),'Conflito')

def test_consecutive_periods_are_allowed(reservation,user,dates):
    _,end=dates
    next_one=s.create_reservation(user,reservation.equipment_id,end,end+timedelta(hours=1),'Consecutiva')
    assert next_one.pk != reservation.pk

def test_preparation_interval_blocks_boundary(settings,reservation,user,dates):
    settings.PREPARATION_MINUTES=15
    s.edit_reservation(user,reservation.pk,1,*dates,'Com preparação')
    end=dates[1]
    with pytest.raises(s.Conflict):
        s.create_reservation(user,reservation.equipment_id,end,end+timedelta(hours=1),'Conflito')

def test_different_equipment_is_available(reservation,user,dates):
    another=Equipment.objects.create(name='Outro notebook',asset_tag='TESTE-2',category='Notebook',pickup_location='TI')
    assert s.create_reservation(user,another.pk,*dates,'Outro equipamento').pk

def test_maintenance_occupies_same_agenda(admin,user,equipment,dates):
    s.create_maintenance(admin,equipment.pk,*dates,'Inspeção fictícia')
    with pytest.raises(s.Conflict):
        s.create_reservation(user,equipment.pk,*dates,'Bloqueada')

def test_maintenance_conflict_and_release(admin,reservation,user,dates):
    with pytest.raises(s.Conflict):
        s.create_maintenance(admin,reservation.equipment_id,*dates,'Conflito')
    start=dates[1]+timedelta(days=1)
    block=s.create_maintenance(admin,reservation.equipment_id,start,start+timedelta(hours=1),'Inspeção')
    s.release_maintenance(admin,block.pk,'Manutenção encerrada')
    assert s.create_reservation(user,reservation.equipment_id,start,start+timedelta(hours=1),'Liberada')

def test_foreign_edit_and_cancel_denied(other,reservation,dates):
    with pytest.raises(PermissionDenied):
        s.edit_reservation(other,reservation.pk,1,*dates,'Alteração indevida')
    with pytest.raises(PermissionDenied):
        s.cancel_reservation(other,reservation.pk,1,'Indevido')

def test_edit_moves_occupancy_and_increments_version(user,reservation,dates):
    start,end=(d+timedelta(days=1) for d in dates)
    result=s.edit_reservation(user,reservation.pk,1,start,end,'Nova finalidade')
    assert result.version==2
    assert result.occupancy.starts_at==start
    with pytest.raises(s.Conflict):
        s.edit_reservation(user,reservation.pk,1,start,end,'Versão antiga')

def test_cancel_frees_agenda_and_requires_reason(user,reservation,dates):
    with pytest.raises(ValidationError):
        s.cancel_reservation(user,reservation.pk,1,'')
    result=s.cancel_reservation(user,reservation.pk,1,'Não será necessário')
    assert result.status=='cancelled'
    assert not Occupancy.objects.get(reservation=result).active
    assert s.create_reservation(user,result.equipment_id,*dates,'Nova reserva')

def test_admin_must_justify_edit(admin,reservation,dates):
    with pytest.raises(ValidationError):
        s.edit_reservation(admin,reservation.pk,1,*dates,'Alteração')
    result=s.edit_reservation(admin,reservation.pk,1,*dates,'Alteração',reason='Ajuste solicitado')
    assert result.last_admin_id==admin.pk

def test_admin_on_behalf_of_user(admin,user,equipment,dates):
    result=s.create_reservation(admin,equipment.pk,*dates,'Em nome do solicitante',user_id=user.pk,reason='Solicitação da área')
    assert result.user_id==user.pk and result.last_admin_id==admin.pk

def test_regular_user_cannot_choose_responsible(user,other,equipment,dates):
    with pytest.raises(PermissionDenied):
        s.create_reservation(user,equipment.pk,*dates,'Indevido',user_id=other.pk)

def test_inactive_equipment_cannot_be_booked(user,equipment,dates):
    equipment.status='inactive';equipment.save()
    with pytest.raises(ValidationError):
        s.create_reservation(user,equipment.pk,*dates,'Indevido')

def test_checkout_return_and_overdue(admin,user,reservation,dates):
    start,end=dates
    with pytest.raises(ValidationError):
        s.transition(admin,reservation.pk,1,'return','Bom')
    with pytest.raises(ValidationError):
        s.transition(admin,reservation.pk,1,'checkout','Bom')
    with patch('django.utils.timezone.now',return_value=start):
        in_use=s.transition(admin,reservation.pk,1,'checkout','Sem avarias')
        assert in_use.status=='in_use' and in_use.checked_out_at==start
        with pytest.raises(ValidationError):
            s.cancel_reservation(user,in_use.pk,2,'Cancelamento')
    with patch('django.utils.timezone.now',return_value=end+timedelta(minutes=1)):
        assert in_use.overdue
        with pytest.raises(s.Conflict):
            s.create_reservation(user,reservation.equipment_id,end+timedelta(hours=1),end+timedelta(hours=2),'Ainda não voltou')
        returned=s.transition(admin,in_use.pk,2,'return','Conferido sem avarias')
        assert returned.status=='completed' and returned.returned_at
        assert Movement.objects.filter(reservation=returned).count()==2
        assert not returned.overdue

def test_early_checkout_adjusts_schedule_audits_and_invalidates_reminder(admin,reservation,dates):
    now=dates[0]-timedelta(hours=1)
    with patch('django.utils.timezone.now',return_value=now):
        with pytest.raises(ValidationError,match='justificativa'):
            s.transition(admin,reservation.pk,1,'checkout','Sem avarias',reason='   ')
        result=s.transition(admin,reservation.pk,1,'checkout','Sem avarias',reason='Reunião antecipada pela área')
    assert result.status=='in_use' and result.version==2
    assert result.starts_at==now and result.checked_out_at==now and result.ends_at==dates[1]
    assert result.occupancy.starts_at==now
    movement=Movement.objects.get(reservation=result)
    assert movement.actor_id==admin.pk and movement.kind=='checkout'
    entry=Audit.objects.get(entity='Reservation',entity_id=result.pk,action='checkout')
    assert entry.reason=='Reunião antecipada pela área' and entry.changes['early_checkout']
    assert entry.changes['before']['starts_at']==str(dates[0])
    assert entry.changes['after']['starts_at']==str(now)
    assert not result.notifications.filter(event='reminder',state='pending').exists()
    assert result.notifications.filter(event='changed',reservation_version=2,state='pending').count()==2

def test_early_checkout_revalidates_entire_anticipated_period(admin,user,reservation,dates):
    prior=s.create_reservation(user,reservation.equipment_id,dates[0]-timedelta(hours=2),dates[0],'Reserva anterior')
    with patch('django.utils.timezone.now',return_value=dates[0]-timedelta(hours=1)),pytest.raises(s.Conflict):
        s.transition(admin,reservation.pk,1,'checkout','Bom',reason='Adiantamento solicitado')
    reservation.refresh_from_db()
    assert reservation.status=='confirmed' and reservation.starts_at==dates[0] and reservation.version==1
    assert not reservation.movements.exists()
    assert reservation.occupancy.starts_at==dates[0]

def test_early_checkout_cannot_cross_future_maintenance(admin,reservation,dates):
    s.create_maintenance(admin,reservation.equipment_id,dates[0]-timedelta(minutes=45),
                         dates[0]-timedelta(minutes=30),'Inspeção')
    with patch('django.utils.timezone.now',return_value=dates[0]-timedelta(hours=1)),pytest.raises(s.Conflict):
        s.transition(admin,reservation.pk,1,'checkout','Bom',reason='Adiantamento solicitado')
    reservation.refresh_from_db()
    assert reservation.status=='confirmed' and reservation.starts_at==dates[0]

def test_early_checkout_requires_admin_even_with_reason(user,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]-timedelta(hours=1)),pytest.raises(PermissionDenied):
        s.transition(user,reservation.pk,1,'checkout','Bom',reason='Adiantamento')

def test_early_checkout_rejects_stale_version(admin,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]-timedelta(hours=1)),pytest.raises(s.Conflict):
        s.transition(admin,reservation.pk,0,'checkout','Bom',reason='Adiantamento')

def test_late_checkout_still_requires_manual_rescheduling(admin,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[1]+timedelta(minutes=1)),pytest.raises(ValidationError,match='terminou'):
        s.transition(admin,reservation.pk,1,'checkout','Bom',reason='Justificativa não estende a devolução')

def test_early_checkout_rollback_keeps_original_schedule(admin,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]-timedelta(hours=1)):
        with patch('core.notifications.enqueue',side_effect=RuntimeError('Falha fictícia')),pytest.raises(RuntimeError):
            s.transition(admin,reservation.pk,1,'checkout','Bom',reason='Adiantamento')
    reservation.refresh_from_db()
    assert reservation.starts_at==dates[0] and reservation.status=='confirmed' and reservation.version==1
    assert reservation.occupancy.starts_at==dates[0] and not reservation.movements.exists()

def test_clock_does_not_automatically_checkout(reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[1]+timedelta(days=1)):
        reservation.refresh_from_db()
        assert reservation.status=='confirmed' and reservation.checked_out_at is None

def test_no_show_requires_admin_and_time(admin,user,reservation,dates):
    with pytest.raises(PermissionDenied):
        s.transition(user,reservation.pk,1,'no_show','',reason='Ausente')
    with patch('django.utils.timezone.now',return_value=dates[0]):
        result=s.transition(admin,reservation.pk,1,'no_show','',reason='Não compareceu')
        assert result.status=='no_show' and not result.occupancy.active

def test_ongoing_adjustment_is_admin_only(admin,user,reservation,dates):
    with patch('django.utils.timezone.now',return_value=dates[0]+timedelta(minutes=1)):
        s.transition(admin,reservation.pk,1,'checkout','Bom')
        with pytest.raises(PermissionDenied):
            s.edit_reservation(user,reservation.pk,2,dates[0],dates[1]+timedelta(hours=1),'Ajuste')
        result=s.edit_reservation(admin,reservation.pk,2,dates[0],dates[1]+timedelta(hours=1),'Ajuste',reason='Prorrogação autorizada')
        assert result.status=='in_use' and result.version==3

def test_one_physical_loan_even_with_later_booking(admin,user,reservation,dates):
    start,end=dates
    later=s.create_reservation(user,reservation.equipment_id,end,end+timedelta(hours=1),'Próxima')
    with patch('django.utils.timezone.now',return_value=start):
        s.transition(admin,reservation.pk,1,'checkout','Bom')
    with patch('django.utils.timezone.now',return_value=end):
        with pytest.raises(s.Conflict):
            s.transition(admin,later.pk,1,'checkout','Bom')

def test_equipment_with_history_is_protected(reservation):
    with pytest.raises(ProtectedError):
        reservation.equipment.delete()

def test_transaction_rollback_keeps_no_partial_booking(user,equipment,dates):
    with patch('core.notifications.enqueue',side_effect=RuntimeError('Falha fictícia')):
        with pytest.raises(RuntimeError):
            s.create_reservation(user,equipment.pk,*dates,'Rollback')
    assert not Reservation.objects.exists()
    assert not Occupancy.objects.exists()
    assert not Audit.objects.exists()

def test_postgres_constraint_rejects_direct_overlapping_insert(admin,reservation,dates):
    if connection.vendor!='postgresql':
        pytest.skip('Restrição de exclusão exige PostgreSQL')
    with pytest.raises(IntegrityError),transaction.atomic():
        Occupancy.objects.create(equipment=reservation.equipment,starts_at=dates[0],ends_at=dates[1],created_by=admin,reason='Bypass')

@pytest.mark.django_db(transaction=True)
def test_simultaneous_confirmations_have_one_winner():
    if connection.vendor!='postgresql':
        pytest.skip('Concorrência real exige PostgreSQL')
    owner=User.objects.create(username='concurrency.ficticio')
    item=Equipment.objects.create(name='Teste concorrente',asset_tag='CONCORRENCIA',category='Notebook',pickup_location='TI')
    start=timezone.now()+timedelta(days=3);end=start+timedelta(hours=1)
    barrier=Barrier(2)
    def book():
        connections.close_all()
        try:
            actor=User.objects.get(pk=owner.pk)
            barrier.wait(timeout=10)
            try:
                s.create_reservation(actor,item.pk,start,end,'Concorrência')
                return 'confirmed'
            except s.Conflict:
                return 'conflict'
        finally:
            connections.close_all()
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(lambda _:book(),range(2)))
    assert sorted(outcomes)==['confirmed','conflict']
    assert Reservation.objects.filter(equipment=item).count()==1

@pytest.mark.django_db(transaction=True)
def test_two_workers_do_not_send_same_event_twice(settings):
    if connection.vendor!='postgresql':
        pytest.skip('Concorrência de workers exige PostgreSQL')
    from core.notifications import process_one
    settings.ALLOW_EXTERNAL_SEND=True
    owner=User.objects.create(username='worker.ficticio',email='worker@example.invalid')
    item=Equipment.objects.create(name='Teste worker',asset_tag='WORKER',category='Notebook',pickup_location='TI')
    start=timezone.now()+timedelta(days=3)
    reservation=s.create_reservation(owner,item.pk,start,start+timedelta(hours=1),'Worker')
    Notification.objects.exclude(reservation=reservation,channel='email',event='confirmed').delete()
    barrier=Barrier(2)
    def work():
        connections.close_all()
        try:
            barrier.wait(timeout=10)
            return process_one()
        finally:
            connections.close_all()
    with patch('core.notifications.send_email') as provider,ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(lambda _:work(),range(2)))
        provider.assert_called_once()
    assert sorted(outcomes)==[False,True]
    assert Notification.objects.get().state=='sent'
