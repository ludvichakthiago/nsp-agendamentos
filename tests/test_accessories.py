import json
import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from core import services
from core.models import Reservation, Audit
from core.notifications import render_message, render_slack_blocks


@pytest.mark.parametrize('selected', [{}, {'accessory_hdmi': True, 'accessory_mouse': True},
    {'accessory_other': True}, {'accessory_other': True, 'accessory_details': 'Adaptador USB-C'}])
def test_review_confirm_edit_accessories(client, user, equipment, dates, selected):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    data = {'equipment': equipment.pk, 'starts_at': timezone.localtime(dates[0]).strftime('%Y-%m-%dT%H:%M'),
            'ends_at': timezone.localtime(dates[1]).strftime('%Y-%m-%dT%H:%M'),
            'purpose': 'Apresentação', 'contact_extension': '1234', 'usage_location': 'Sala fictícia', **selected}
    review = client.post('/reservas/nova/', data)
    assert review.context['preview']
    assert not Reservation.objects.exists()
    # Use the actual hidden fields returned by the review, including checkbox values.
    from html.parser import HTMLParser
    class Inputs(HTMLParser):
        values = None
        def __init__(self):
            super().__init__(); self.values = {}
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'input' and attrs.get('type') == 'hidden':
                self.values[attrs['name']] = attrs.get('value', '')
    inputs = Inputs(); inputs.feed(review.content.decode())
    confirmed = client.post('/reservas/nova/', {**inputs.values, 'confirm': 'yes'})
    assert confirmed.status_code == 302, (confirmed.context['form'].errors, inputs.values)
    item = Reservation.objects.get()
    assert item.accessory_hdmi == selected.get('accessory_hdmi', False)
    assert item.accessory_mouse == selected.get('accessory_mouse', False)
    assert item.accessory_other == selected.get('accessory_other', False)
    assert item.accessory_details == selected.get('accessory_details', '')
    assert client.get(f'/reservas/{item.pk}/editar/').context['form'].initial['accessory_other'] == item.accessory_other
    assert item.accessories_display in render_message(item, 'confirmed')
    assert item.accessories_display in client.get(confirmed.url).content.decode()
    updated = client.post(f'/reservas/{item.pk}/editar/', {**data, 'accessory_other': '',
        'accessory_hdmi': '', 'accessory_mouse': '', 'accessory_details': 'Não manter', 'version': 1, 'confirm': 'yes'})
    assert updated.status_code == 302
    item.refresh_from_db()
    assert item.accessories_display == '' and item.accessory_details == ''
    assert Audit.objects.filter(entity_id=item.pk, action='edited').get().changes['before']['accessory_other'] == str(selected.get('accessory_other', False))


def test_other_length_and_slack_plain_text(user, equipment, dates):
    with pytest.raises(ValidationError):
        services.create_reservation(user, equipment.pk, *dates, 'Teste', accessory_other=True, accessory_details='a' * 501)
    assert not Reservation.objects.exists()
    item = services.create_reservation(user, equipment.pk, *dates, 'Teste', accessory_other=True, accessory_details='<@TEST> adaptador')
    block = next(b for b in render_slack_blocks(item, 'confirmed') if '<@TEST>' in json.dumps(b, ensure_ascii=False))
    assert block['text']['type'] == 'plain_text'
    services.edit_reservation(user, item.pk, 1, *dates, 'Nova finalidade')
    item.refresh_from_db()
    assert item.accessory_details == '<@TEST> adaptador'


@pytest.mark.parametrize('event', ['confirmed', 'changed', 'cancelled', 'reminder', 'return_reminder'])
@pytest.mark.parametrize('selected, expected', [
    ({}, ''),
    ({'accessory_hdmi': True}, 'Cabo HDMI'),
    ({'accessory_mouse': True}, 'Mouse'),
    ({'accessory_hdmi': True, 'accessory_mouse': True}, 'Cabo HDMI, Mouse'),
    ({'accessory_other': True, 'accessory_details': 'Adaptador USB-C'}, 'Adaptador USB-C'),
    ({'accessory_other': True}, 'Outro acessório'),
])
def test_slack_accessories_only_when_selected(user, equipment, dates, event, selected, expected):
    item = services.create_reservation(user, equipment.pk, *dates, 'Teste', **selected)
    sections = [b['text'] for b in render_slack_blocks(item, event)
                if b.get('text', {}).get('text', '').startswith('🎒 Acessórios solicitados')]
    body = render_message(item, event)
    if expected:
        assert len(sections) == 1
        assert sections[0]['type'] == 'plain_text'
        assert sections[0]['text'] == f'🎒 Acessórios solicitados\n{expected}'
        assert f'Acessórios: {expected}' in body
    else:
        assert sections == []
        assert 'Acessórios:' not in body

