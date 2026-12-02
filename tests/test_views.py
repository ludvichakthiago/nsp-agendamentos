from datetime import timedelta
from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
import pytest
from django.test import Client
from django.utils import timezone
from core.models import Reservation, Equipment, Notification

@pytest.fixture
def logged(client,user):
    client.force_login(user,backend='core.authentication.CorporateBackend')
    return client

@pytest.mark.parametrize('path',['/','/reservas/','/reservas/nova/','/calendario/'])
def test_user_pages_render(logged,path):
    assert logged.get(path).status_code==200

def test_form_keeps_minimum_date_without_extra_guidance(logged,settings):
    settings.MIN_NOTICE_MINUTES=0
    now=datetime(2026,11,3,19,37,30,tzinfo=dt_timezone.utc)
    with patch('django.utils.timezone.now',return_value=now):
        response=logged.get('/reservas/nova/')
    assert 'min="2026-11-03"' in response.content.decode()
    assert 'A partir de' not in response.content.decode()
    assert 'Horários de Brasília.' not in response.content.decode()
    assert 'Data e Hora da Retirada' in response.content.decode()
    assert '<strong>equipe de TI</strong>' in response.content.decode()

def test_ongoing_admin_edit_does_not_require_future_pickup(admin,reservation):
    from core.forms import ReservationForm
    form=ReservationForm(actor=admin,editing=True,allow_past=True)
    assert 'min' not in form.fields['starts_at'].widget.widgets[0].attrs

@pytest.mark.parametrize('path',['/ti/equipamentos/','/ti/equipamentos/novo/','/ti/manutencao/','/ti/notificacoes/','/ti/auditoria/'])
def test_admin_routes_are_enforced(logged,path):
    assert logged.get(path).status_code==403
    assert logged.post(path,{}).status_code==403

@pytest.mark.parametrize('path',['/','/ti/equipamentos/','/ti/equipamentos/novo/','/ti/manutencao/','/ti/notificacoes/','/ti/auditoria/','/reservas/'])
def test_admin_pages_render(client,admin,path):
    client.force_login(admin,backend='core.authentication.CorporateBackend')
    assert client.get(path).status_code==200

def test_third_party_details_and_edit_are_forbidden(client,other,reservation):
    client.force_login(other,backend='core.authentication.CorporateBackend')
    for path in [f'/reservas/{reservation.pk}/',f'/reservas/{reservation.pk}/editar/',f'/reservas/{reservation.pk}/operacao/cancel/']:
        assert client.get(path).status_code==403
        assert client.post(path,{}).status_code==403

def test_calendar_privacy_and_equipment_filter(client,other,reservation,dates):
    client.force_login(other,backend='core.authentication.CorporateBackend')
    params={'start':timezone.localtime(dates[0]).date().isoformat(),'end':timezone.localtime(dates[1]+timedelta(days=1)).date().isoformat()}
    response=client.get('/api/disponibilidade/',params)
    assert response.status_code==200
    event=response.json()['events'][0]
    assert event['title']=='Reservado' and event['url'] is None
    body=response.content.decode()
    assert reservation.purpose not in body and reservation.responsible_name not in body
    assert client.get('/api/disponibilidade/',{**params,'equipment':'999999'}).json()['events']==[]

def test_bad_calendar_period_is_clear_error(logged):
    response=logged.get('/api/disponibilidade/',{'start':'inválido','end':'inválido'})
    assert response.status_code==400 and response.json()['error']

def test_review_then_confirm_and_cancel(logged,equipment,dates):
    data={'equipment':equipment.pk,'starts_at':timezone.localtime(dates[0]).strftime('%Y-%m-%dT%H:%M'),
          'ends_at':timezone.localtime(dates[1]).strftime('%Y-%m-%dT%H:%M'),'purpose':'Reserva pela interface','contact_extension': '1234', 'usage_location':'Sala de teste','notes':''}
    preview=logged.post('/reservas/nova/',data)
    assert preview.status_code==200 and 'Confira sua reserva' in preview.content.decode()
    assert not Reservation.objects.exists()
    back=logged.post('/reservas/nova/',{**data,'back':'yes'})
    assert 'Conferir reserva →' in back.content.decode()
    confirm=logged.post('/reservas/nova/',{**data,'confirm':'yes'})
    assert confirm.status_code==302 and Reservation.objects.count()==1
    reservation=Reservation.objects.get()
    assert logged.get(confirm.url).status_code==200
    assert logged.get(f'/reservas/{reservation.pk}/editar/').status_code==200
    cancelled=logged.post(f'/reservas/{reservation.pk}/operacao/cancel/',{'version':1,'reason':'Não será necessário','confirm':'on'})
    assert cancelled.status_code==302
    reservation.refresh_from_db();assert reservation.status=='cancelled'

def test_csrf_and_logout(logged,user):
    secured=Client(enforce_csrf_checks=True)
    secured.force_login(user,backend='core.authentication.CorporateBackend')
    assert secured.post('/sair/').status_code==403
    assert secured.get('/sair/').status_code==405
    assert logged.post('/sair/').status_code==302
    assert '_auth_user_id' not in logged.session

def test_requires_confirmation_checkbox(logged,reservation):
    response=logged.post(f'/reservas/{reservation.pk}/operacao/cancel/',{'version':1,'reason':'Teste'})
    assert response.status_code==200
    reservation.refresh_from_db();assert reservation.status=='confirmed'

def test_early_checkout_form_requires_reason_and_adjusts_in_one_operation(client,admin,reservation,dates):
    url=f'/reservas/{reservation.pk}/operacao/checkout/'
    with patch('django.utils.timezone.now',return_value=dates[0]-timedelta(hours=1)):
        client.force_login(admin,backend='core.authentication.CorporateBackend')
        page=client.get(url)
        assert 'Justificativa da retirada antecipada' in page.content.decode()
        denied=client.post(url,{'version':1,'condition':'Bom','confirm':'on'})
        assert denied.status_code==200
        reservation.refresh_from_db();assert reservation.status=='confirmed'
        result=client.post(url,{'version':1,'condition':'Bom','confirm':'on','reason':'Reunião antecipada'})
        assert result.status_code==302
        reservation.refresh_from_db()
        assert reservation.status=='in_use' and reservation.starts_at==dates[0]-timedelta(hours=1)

def test_equipment_edit_preserves_zero_and_detects_stale_change(client,admin,equipment):
    client.force_login(admin,backend='core.authentication.CorporateBackend')
    data={'name':equipment.name,'asset_tag':'000004','category':'Projetor','description':'',
          'pickup_location':'TI fictícia','status':'active','user_notes':'','reason':'Atualização fictícia','revision':equipment.updated_at.isoformat(),'confirm':'on'}
    assert client.post(f'/ti/equipamentos/{equipment.pk}/',data).status_code==302
    response=client.post(f'/ti/equipamentos/{equipment.pk}/',data)
    assert response.status_code==200 and 'foi alterado' in response.content.decode()
    equipment.refresh_from_db();assert equipment.asset_tag=='000004'
