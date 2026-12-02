from datetime import timedelta
from html.parser import HTMLParser
import pytest
from django.utils import timezone
from core.models import Reservation


def values(equipment, start, end):
    start, end = timezone.localtime(start), timezone.localtime(end)
    return {'equipment': equipment.pk, 'starts_at_0': start.strftime('%Y-%m-%d'),
            'starts_at_1': start.strftime('%H:%M'), 'ends_at_0': end.strftime('%Y-%m-%d'),
            'ends_at_1': end.strftime('%H:%M'), 'purpose': 'Reuniao de teste',
            'contact_extension': '1234', 'usage_location': 'Sala de teste', 'notes': ''}


class HiddenFields(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.values = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'input' and attrs.get('type') == 'hidden' and attrs.get('name'):
            self.values[attrs['name']] = attrs.get('value', '')


def test_split_fields_survive_review_confirmation_and_midnight(client, user, equipment, dates):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    start = timezone.localtime(dates[0]).replace(hour=23, minute=30, second=0, microsecond=0)
    end = start + timedelta(hours=3)
    response = client.post('/reservas/nova/', values(equipment, start, end))
    assert response.context['preview']
    fields = HiddenFields(response.content.decode()).values
    assert fields['starts_at_0'] == start.strftime('%Y-%m-%d')
    assert fields['starts_at_1'] == '23:30' and fields['ends_at_1'] == '02:30'
    assert client.post('/reservas/nova/', {**fields, 'back': 'yes'}).context['preview'] is False
    assert client.post('/reservas/nova/', {**fields, 'confirm': 'yes'}).status_code == 302
    reservation = Reservation.objects.get(user=user)
    assert reservation.starts_at == start and reservation.ends_at == end
    assert timezone.is_aware(reservation.starts_at)


@pytest.mark.parametrize('missing', ['starts_at_0', 'starts_at_1', 'ends_at_0', 'ends_at_1'])
def test_date_and_time_are_both_required(client, user, equipment, dates, missing):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    data = values(equipment, *dates)
    data.pop(missing)
    response = client.post('/reservas/nova/', {**data, 'confirm': 'yes'})
    assert response.status_code == 200
    assert missing.rsplit('_', 1)[0] in response.context['form'].errors
    assert not Reservation.objects.filter(user=user).exists()


def test_split_fields_edit_existing_reservation(client, user, reservation):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    url = f'/reservas/{reservation.pk}/editar/'
    html = client.get(url).content.decode()
    assert 'name="starts_at_0"' in html and 'name="starts_at_1"' in html
    start, end = reservation.starts_at + timedelta(minutes=10), reservation.ends_at + timedelta(minutes=10)
    data = values(reservation.equipment, start, end)
    response = client.post(url, {**data, 'version': reservation.version, 'confirm': 'yes'})
    assert response.status_code == 302
    reservation.refresh_from_db()
    assert reservation.starts_at == start and reservation.ends_at == end


def test_split_end_still_must_follow_start(client, user, equipment, dates):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    response = client.post('/reservas/nova/', {**values(equipment, dates[1], dates[0]), 'confirm': 'yes'})
    assert response.status_code == 200 and response.context['form'].non_field_errors()
    assert not Reservation.objects.filter(user=user).exists()
