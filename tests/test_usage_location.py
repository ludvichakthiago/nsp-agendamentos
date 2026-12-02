import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from core.models import Reservation, Audit
from core import services


def data(equipment,dates):
    return {'equipment':equipment.pk,'starts_at':timezone.localtime(dates[0]).strftime('%Y-%m-%dT%H:%M'),
            'ends_at':timezone.localtime(dates[1]).strftime('%Y-%m-%dT%H:%M'),
            'purpose':'Reunião de teste','contact_extension':'1234','usage_location':'Sala de teste','notes':''}


def test_location_required_in_web_flow(client,user,equipment,dates):
    client.force_login(user,backend='core.authentication.CorporateBackend')
    values=data(equipment,dates);values.pop('usage_location')
    response=client.post('/reservas/nova/',{**values,'confirm':'yes'})
    assert response.status_code==200 and 'usage_location' in response.context['form'].errors
    assert not Reservation.objects.filter(user=user).exists()


def test_location_survives_preview_confirmation_edit_and_audit(client,user,equipment,dates):
    client.force_login(user,backend='core.authentication.CorporateBackend')
    values=data(equipment,dates)
    response=client.post('/reservas/nova/',values)
    assert response.context['preview'] and values['usage_location'] in response.content.decode()
    assert client.post('/reservas/nova/',{**values,'confirm':'yes'}).status_code==302
    result=Reservation.objects.get(user=user)
    assert result.usage_location==values['usage_location']
    assert values['usage_location'] in client.get(f'/reservas/{result.pk}/').content.decode()
    edit=client.get(f'/reservas/{result.pk}/editar/')
    assert edit.context['form']['usage_location'].value()==values['usage_location']
    assert client.post(f'/reservas/{result.pk}/editar/',{**values,'version':result.version,
        'contact_extension':'1234','usage_location':'Outro local de teste','confirm':'yes'}).status_code==302
    result.refresh_from_db()
    assert result.usage_location=='Outro local de teste'
    audit=Audit.objects.filter(entity='Reservation',entity_id=result.pk,action='edited').get()
    assert audit.changes['before']['usage_location']=='Sala de teste'
    assert audit.changes['after']['usage_location']=='Outro local de teste'


@pytest.mark.parametrize('location',['',' ','x'*501])
def test_invalid_explicit_location_rejected_by_service(user,equipment,dates,location):
    with pytest.raises(ValidationError,match='local de utilização'):
        services.create_reservation(user,equipment.pk,*dates,'Teste',usage_location=location)


def test_location_not_exposed_on_other_users_calendar(client,other,reservation,dates):
    reservation.usage_location='Local privado da reserva';reservation.save()
    client.force_login(other,backend='core.authentication.CorporateBackend')
    response=client.get('/api/disponibilidade/',{'start':dates[0].isoformat(),'end':dates[1].isoformat()})
    assert reservation.usage_location not in response.content.decode()


def test_active_cards_are_clickable_and_form_has_compact_equal_textareas(client,user,equipment):
    client.force_login(user,backend='core.authentication.CorporateBackend')
    assert 'equipment-clickable' in client.get('/').content.decode()
    response=client.get('/reservas/nova/',{'equipment':equipment.pk})
    assert str(response.context['form']['equipment'].value())==str(equipment.pk)
    form=response.context['form']
    assert form.fields['purpose'].widget.attrs['rows']==form.fields['usage_location'].widget.attrs['rows']==2
