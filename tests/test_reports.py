import csv
from datetime import datetime, timedelta
from io import StringIO
from unittest.mock import patch
from zoneinfo import ZoneInfo
import pytest
from core.models import Equipment, Reservation

pytestmark = pytest.mark.django_db
ZONE = ZoneInfo('America/Sao_Paulo')
PERIOD = {'start': '2026-11-01', 'end': '2026-11-30'}


def export_rows(response):
    return list(csv.reader(StringIO(b''.join(response.streaming_content).decode('utf-8-sig')), delimiter=';'))


@pytest.fixture
def report_data(client, admin, user, equipment):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    second = Equipment.objects.create(name='Notebook teste', asset_tag='0010', category='Notebook', pickup_location='TI')

    def create(day, hour=9, minute=0, status='confirmed', item=equipment, department='Financeiro'):
        start = datetime(2026, 11, day, hour, minute, tzinfo=ZONE)
        return Reservation.objects.create(equipment=item, user=user, responsible_name='Ana Exemplo',
            department=department, purpose='Reuniao', usage_location='Sala ficticia', starts_at=start,
            ends_at=start+timedelta(hours=1), status=status)

    first = create(1, hour=0)
    late = create(20, status='in_use')
    completed = create(21, status='completed')
    cancelled = create(22, status='cancelled')
    other_equipment = create(21, item=second, department='TI')
    # Reservas que tocam as fronteiras locais, mas cuja retirada esta fora do periodo.
    before = create(1)
    before.starts_at = datetime(2026, 10, 31, 23, 59, tzinfo=ZONE)
    before.ends_at = before.starts_at + timedelta(hours=2)
    before.save()
    after = create(30)
    after.starts_at = datetime(2026, 12, 1, 0, 0, tzinfo=ZONE)
    after.ends_at = after.starts_at + timedelta(hours=1)
    after.save()
    return {'first': first, 'late': late, 'completed': completed, 'cancelled': cancelled,
            'other': other_equipment, 'equipment': equipment}


def test_reports_require_admin_including_export(client, user):
    assert client.get('/ti/relatorios/', PERIOD).status_code == 302
    client.force_login(user, backend='core.authentication.CorporateBackend')
    assert client.get('/ti/relatorios/', PERIOD).status_code == 403
    assert client.get('/ti/relatorios/', {**PERIOD, 'export': 'csv'}).status_code == 403
    assert '/ti/relatorios/' not in client.get('/').content.decode()


def test_report_counts_and_sao_paulo_boundaries(client, report_data):
    with patch('django.utils.timezone.now', return_value=datetime(2026, 11, 21, 12, tzinfo=ZONE)):
        response = client.get('/ti/relatorios/', PERIOD)
    assert response.status_code == 200
    assert response.context['totals'] == {'total': 5, 'completed': 1, 'in_use': 1, 'overdue': 1}
    rows = list(response.context['by_equipment'])
    assert sum(row['total'] for row in rows) == 5
    assert {row['equipment__asset_tag'] for row in rows} == {'000004', '0010'}
    assert response['Cache-Control'] == 'private, no-store'
    html = response.content.decode()
    assert 'Relatórios' in html and 'data-team-presence' in html
    assert html.index('class="sidebar-bottom"') < html.index('data-team-presence')


def test_filters_are_combined_and_find_number(client, report_data):
    response = client.get('/ti/relatorios/', {**PERIOD, 'equipment': report_data['equipment'].pk,
        'status': 'completed', 'user': 'Ana', 'department': 'Financeiro', 'q': '000004'})
    assert response.context['totals']['total'] == 1
    assert response.context['page'].object_list[0].pk == report_data['completed'].pk
    response = client.get('/ti/relatorios/', {**PERIOD, 'q': report_data['cancelled'].number})
    assert response.context['page'].object_list[0].pk == report_data['cancelled'].pk


@pytest.mark.parametrize('extra', [
    {'start': 'bad'}, {'start': '2026-12-01'}, {'start': ''}, {'end': '9999-12-31'},
    {'status': 'unknown'}, {'equipment': '99999999'}, {'export': 'xlsx'},
])
def test_invalid_filters_never_export_an_unfiltered_report(client, admin, extra):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    response = client.get('/ti/relatorios/', {**PERIOD, 'export': 'csv', **extra})
    assert response.status_code == 400
    assert response['Content-Type'].startswith('text/html')
    assert response.context['report_valid'] is False


def test_csv_includes_snapshot_data_and_escapes_formulas(client, report_data):
    first = report_data['first']
    first.purpose = '=HYPERLINK("https://example.invalid","teste")'
    first.department = '\t=1+1'
    first.save()
    response = client.get('/ti/relatorios/', {**PERIOD, 'equipment': first.equipment_id, 'export': 'csv'})
    assert response.status_code == 200 and response.streaming
    assert 'attachment;' in response['Content-Disposition']
    rows = export_rows(response)
    assert len(rows) == 5
    data = next(row for row in rows[1:] if row[0] == first.number)
    assert data[2] == '000004'
    assert data[4].startswith("'\t=") and data[5].startswith("'=HYPERLINK")
    assert data[7] == '01/11/2026 00:00'
    assert data[6] == 'Sala ficticia'


def test_csv_contains_every_page(client, admin, user, equipment):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    start = datetime(2026, 11, 15, 10, tzinfo=ZONE)
    Reservation.objects.bulk_create([Reservation(equipment=equipment, user=user,
        responsible_name='Pessoa ficticia', purpose='Teste', starts_at=start+timedelta(minutes=i),
        ends_at=start+timedelta(hours=2, minutes=i)) for i in range(30)])
    page = client.get('/ti/relatorios/', PERIOD).context['page']
    assert len(page.object_list) == 25 and page.paginator.count == 30
    second = client.get('/ti/relatorios/', {**PERIOD, 'page': '2'})
    assert len(second.context['page'].object_list) == 5
    response = client.get('/ti/relatorios/', {**PERIOD, 'page': '2', 'export': 'csv'})
    assert len(export_rows(response)) == 31


def test_report_defaults_and_empty_state(client, admin):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    with patch('django.utils.timezone.now', return_value=datetime(2026, 11, 21, 12, tzinfo=ZONE)):
        response = client.get('/ti/relatorios/')
    assert response.context['form'].cleaned_data['start'].isoformat() == '2026-11-01'
    assert response.context['form'].cleaned_data['end'].isoformat() == '2026-11-21'
    assert response.context['totals']['total'] == 0
    assert 'Nenhuma reserva encontrada' in response.content.decode()
    assert client.post('/ti/relatorios/', {}).status_code == 405


def test_search_with_non_ascii_numeric_text_does_not_fail(client, report_data):
    response = client.get('/ti/relatorios/', {**PERIOD, 'q': '²'})
    assert response.status_code == 200 and response.context['totals']['total'] == 0
