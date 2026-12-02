import json
from unittest.mock import patch
import pytest
from django.utils import timezone
from core.notifications import render_slack_blocks, send_slack, send_slack_text, render_message


@pytest.mark.parametrize('event,title', [
    ('confirmed', '✅ Reserva confirmada'), ('changed', '📝 Reserva alterada'),
    ('cancelled', '❌ Reserva cancelada'), ('reminder', '⏰ Retirada em uma hora'),
    ('return_reminder', '⏰ Devolução em uma hora')])
def test_event_layout_and_reservation_link(reservation, settings, event, title):
    blocks = render_slack_blocks(reservation, event)
    assert blocks[0]['text']['text'] == title
    assert '000004' in blocks[1]['text']['text']
    assert reservation.number in blocks[1]['text']['text']
    assert reservation.responsible_name in blocks[2]['text']['text']
    assert reservation.equipment.pickup_location in blocks[4]['text']['text']
    button = blocks[5]['elements'][0]
    assert button['url'] == f'{settings.APP_URL.rstrip("/")}/reservas/{reservation.pk}/'
    assert button['text']['text'] == 'Ver reserva ↗'
    expected = reservation.ends_at if event == 'return_reminder' else reservation.starts_at
    assert timezone.localtime(expected).strftime('%d/%m/%Y às %H:%M') in blocks[3]['fields'][0]['text']
    assert ('Devolução' if event == 'return_reminder' else 'Retirada') in blocks[3]['fields'][0]['text']


def test_free_text_is_never_slack_markup(reservation, settings):
    settings.SLACK_BOT_TOKEN = 'mock-only'
    settings.SLACK_CHANNEL_ID = 'mock-channel'
    reservation.responsible_name = '<!channel> <@USER> *Nome* & teste'
    body = render_message(reservation, 'confirmed')
    notice = reservation.notifications.filter(channel='slack', event='confirmed').get()
    with patch('core.notifications.urlopen') as request:
        request.return_value.__enter__.return_value.read.return_value = b'{"ok":true}'
        send_slack(notice, reservation, body)
    payload = json.loads(request.call_args.args[0].data)
    assert payload['blocks'][2]['text']['type'] == 'plain_text'
    assert reservation.responsible_name in payload['blocks'][2]['text']['text']
    assert '<!channel>' not in payload['text']
    assert '&lt;!channel&gt;' in payload['text']
    assert payload['mrkdwn'] is False and payload['link_names'] is False
    assert payload['unfurl_links'] is False and payload['unfurl_media'] is False
    assert reservation.number in payload['text'] and reservation.equipment.asset_tag in payload['text']


def test_manual_test_remains_plain_text(settings):
    settings.SLACK_BOT_TOKEN = 'mock-only'
    settings.SLACK_CHANNEL_ID = 'mock-channel'
    with patch('core.notifications.urlopen') as request:
        request.return_value.__enter__.return_value.read.return_value = b'{"ok":true}'
        send_slack_text('Teste manual', 'mock-test')
    payload = json.loads(request.call_args.args[0].data)
    assert payload['blocks'] == [{'type': 'section', 'text': {'type': 'plain_text', 'text': 'Teste manual'}}]
