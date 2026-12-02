from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
from django.utils import timezone


def test_selected_calendar_day_prefills_both_dates_and_equipment(client,user,equipment):
    with patch('django.utils.timezone.now',return_value=datetime(2026,11,4,18,tzinfo=dt_timezone.utc)):
        client.force_login(user,backend='core.authentication.CorporateBackend')
        response=client.get('/reservas/nova/',{'date':'2026-11-20','equipment':equipment.pk})
    form=response.context['form']
    start=timezone.localtime(form.initial['starts_at']);end=timezone.localtime(form.initial['ends_at'])
    assert start.strftime('%Y-%m-%d %H:%M')=='2026-11-20 09:00'
    assert end.strftime('%Y-%m-%d %H:%M')=='2026-11-20 10:00'
    assert str(form.initial['equipment'])==str(equipment.pk)


def test_today_prefill_uses_server_minute_not_past_nine_am(client,user,settings):
    settings.MIN_NOTICE_MINUTES=0
    now=datetime(2026,11,4,21,35,49,tzinfo=dt_timezone.utc)
    with patch('django.utils.timezone.now',return_value=now):
        client.force_login(user,backend='core.authentication.CorporateBackend')
        form=client.get('/reservas/nova/',{'date':'2026-11-04'}).context['form']
    assert timezone.localtime(form.initial['starts_at']).strftime('%Y-%m-%d %H:%M')=='2026-11-04 18:35'
    assert timezone.localtime(form.initial['ends_at']).strftime('%Y-%m-%d %H:%M')=='2026-11-04 19:35'


def test_minimum_notice_is_respected_in_prefill_and_calendar(client,user,settings):
    settings.MIN_NOTICE_MINUTES=60
    now=datetime(2026,11,4,21,35,49,tzinfo=dt_timezone.utc)
    with patch('django.utils.timezone.now',return_value=now):
        client.force_login(user,backend='core.authentication.CorporateBackend')
        form=client.get('/reservas/nova/',{'date':'2026-11-04'}).context['form']
        calendar=client.get('/calendario/')
    assert timezone.localtime(form.initial['starts_at']).strftime('%H:%M')=='19:36'
    assert 'data-minimum-date="2026-11-04"' in calendar.content.decode()


def test_explicit_datetime_links_are_not_overwritten(client,user):
    client.force_login(user,backend='core.authentication.CorporateBackend')
    form=client.get('/reservas/nova/',{'date':'2026-11-20','starts_at':'2026-11-21T10:00',
        'ends_at':'2026-11-21T11:00'}).context['form']
    assert form.initial['starts_at']=='2026-11-21T10:00'


def test_invalid_date_link_does_not_crash(client,user):
    client.force_login(user,backend='core.authentication.CorporateBackend')
    response=client.get('/reservas/nova/',{'date':'2026-99-99'})
    assert response.status_code==200 and 'starts_at' not in response.context['form'].initial
