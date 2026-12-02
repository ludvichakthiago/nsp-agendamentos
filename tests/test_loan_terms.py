from datetime import timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
import subprocess
import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from pypdf import PdfReader
from core import services
from core.models import LoanDocument, PrintJob
from core.printing import process_one_print, request_print


def checkout(admin, reservation, *, print_term=False):
    return services.transition(admin, reservation.pk, reservation.version, 'checkout', 'Bom estado',
        notes='Conferido com o colaborador', reason='Retirada antecipada autorizada', print_term=print_term)


def test_checkout_snapshot_pdf_and_no_print(admin, reservation, user, dates):
    admin.preferred_name = 'Apelido que não deve entrar no termo'; admin.save()
    user.preferred_name = 'Outro apelido'; user.save()
    reservation.contact_extension = '4321'
    reservation.accessory_mouse = True
    reservation.accessory_hdmi = True
    reservation.save()
    checked = checkout(admin, reservation)
    term = LoanDocument.objects.get()
    reader = PdfReader(BytesIO(bytes(term.pdf)))
    assert len(reader.pages) == 1
    content = ' '.join(reader.pages[0].extract_text().split())
    for text in ('Bruno', 'Ana Exemplo', '4321', '000004', 'Cabo HDMI',
                 'Carimbo e Assinatura', 'FOR-DEMO-01', 'zelar por sua conservação'):
        assert text in content
    assert 'Apelido' not in content and 'Outro apelido' not in content
    assert term.snapshot['registration'] == ''
    assert term.snapshot['pickup'] == timezone.localtime(checked.checked_out_at).strftime('%d/%m/%Y às %H:%M')
    assert term.movement.actor == admin and not PrintJob.objects.exists()
    original = bytes(term.pdf)
    checked.contact_extension = '9999'; checked.save()
    admin.first_name = 'Alterado'; admin.save()
    term.refresh_from_db()
    assert bytes(term.pdf) == original and term.snapshot['extension'] == '4321'


def test_print_failure_rolls_back_checkout(admin, reservation, settings):
    settings.PRINT_ENABLED = False
    with pytest.raises(ValidationError):
        checkout(admin, reservation, print_term=True)
    reservation.refresh_from_db()
    assert reservation.status == 'confirmed' and not LoanDocument.objects.exists()
    with patch('core.loan_terms.generate_pdf', side_effect=RuntimeError('pdf failure')):
        with pytest.raises(RuntimeError):
            checkout(admin, reservation)
    reservation.refresh_from_db()
    assert reservation.status == 'confirmed' and not reservation.movements.exists()


@pytest.fixture
def queued(admin, reservation, settings):
    settings.AUTH_MODE = 'ldap'
    settings.PRINT_ENABLED = True
    settings.PRINT_QUEUE = 'informatica'
    checkout(admin, reservation, print_term=True)
    return PrintJob.objects.get()


def test_cups_submission_and_deduplication(queued):
    result = SimpleNamespace(returncode=0, stdout=b'request id is informatica-42 (1 file(s))\n')
    with patch('core.printing.subprocess.run', return_value=result) as run:
        assert process_one_print()
        assert not process_one_print()
    args, kwargs = run.call_args
    assert args[0][0] == '/usr/bin/lp' and args[0][1:3] == ['-d', 'informatica']
    assert kwargs['input'].startswith(b'%PDF-') and kwargs.get('shell', False) is False
    assert kwargs['timeout'] == 30
    queued.refresh_from_db()
    assert queued.state == 'submitted' and queued.spool_id == 'informatica-42' and queued.attempts == 1
    with pytest.raises(ValidationError):
        request_print(queued.requested_by, queued.document_id, 'Não duplicar')


@pytest.mark.parametrize('failure, expected', [
    (FileNotFoundError(), 'failed'),
    (subprocess.TimeoutExpired('lp', 30), 'uncertain'),
])
def test_cups_failure_does_not_repeat_automatically(queued, failure, expected):
    with patch('core.printing.subprocess.run', side_effect=failure) as run:
        assert process_one_print()
        assert not process_one_print()
        assert run.call_count == 1
    queued.refresh_from_db()
    assert queued.state == expected
    assert queued.document.movement.reservation.status == 'in_use'
    request_print(queued.requested_by, queued.document_id, 'Fila conferida: não houve impressão')
    queued.refresh_from_db()
    assert queued.state == 'pending'


def test_worker_restart_recovers_pending_but_not_ambiguous_sends(queued):
    queued.state = 'submitting'
    queued.lease_until = timezone.now() - timedelta(seconds=1)
    queued.save()
    with patch('core.printing.subprocess.run') as run:
        assert not process_one_print()
        run.assert_not_called()
    queued.refresh_from_db()
    assert queued.state == 'uncertain' and queued.error_code == 'worker_interrupted'


def test_demo_and_disabled_channels_never_print(queued, settings):
    settings.AUTH_MODE = 'demo'
    with patch('core.printing.subprocess.run') as run:
        assert not process_one_print()
        settings.AUTH_MODE = 'ldap'; settings.PRINT_ENABLED = False
        assert not process_one_print()
        run.assert_not_called()
    queued.refresh_from_db()
    assert queued.state == 'pending'


def test_pdf_access_and_retries_are_ti_only(client, user, other, admin, reservation):
    checkout(admin, reservation)
    url = f'/ti/reservas/{reservation.pk}/termo.pdf'
    retry = f'/ti/reservas/{reservation.pk}/imprimir-termo/'
    for account in (user, other):
        client.force_login(account, backend='core.authentication.CorporateBackend')
        assert client.get(url).status_code == 403
        assert client.post(retry, {'reason':'Teste', 'confirm':'on'}).status_code == 403
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    response = client.get(url)
    assert response.status_code == 200 and response.content.startswith(b'%PDF-')
    assert response['Cache-Control'] == 'private, no-store'
    assert client.post(url).status_code == 405
    assert 'Abrir termo em PDF' in client.get(f'/reservas/{reservation.pk}/').content.decode()
    assert client.get(retry).status_code == 200


def test_checkout_view_asks_print_and_persists_choice(client, admin, reservation, settings):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    url = f'/reservas/{reservation.pk}/operacao/checkout/'
    assert 'data-print-dialog' in client.get(url).content.decode()
    data = {'version':1, 'condition':'Bom estado', 'reason':'Retirada antecipada', 'confirm':'on', 'print_term':'yes'}
    denied = client.post(url, data)
    assert denied.status_code == 200 and 'não está habilitada' in denied.content.decode()
    assert not LoanDocument.objects.exists()
    settings.PRINT_ENABLED = True
    with patch('core.printing.printing_available', return_value=True):
        response = client.post(url, data)
        assert response.status_code == 302
        assert PrintJob.objects.count() == 1
        # A repetição da mesma versão não cria outro termo nem outro envio.
        assert client.post(url, data).status_code == 200
        assert PrintJob.objects.count() == 1 and LoanDocument.objects.count() == 1


def test_extension_validation_and_legacy_terms_not_fabricated(user, equipment, dates):
    from core.forms import ReservationForm
    data = {'equipment': equipment.pk, 'starts_at_0':timezone.localtime(dates[0]).strftime('%Y-%m-%d'),
            'starts_at_1':timezone.localtime(dates[0]).strftime('%H:%M'),
            'ends_at_0':timezone.localtime(dates[1]).strftime('%Y-%m-%d'),
            'ends_at_1':timezone.localtime(dates[1]).strftime('%H:%M'),
            'purpose':'Teste', 'usage_location':'Sala'}
    form = ReservationForm(data, actor=user)
    assert not form.is_valid() and 'contact_extension' in form.errors
    assert ReservationForm({**data, 'contact_extension':'1234'}, actor=user).is_valid()
    with pytest.raises(ValidationError):
        services.create_reservation(user, equipment.pk, *dates, 'Teste', contact_extension='x'*21)


def test_pdf_preserves_original_and_refuses_overflow(admin, reservation):
    from core.loan_terms import generate_pdf, ASSETS
    checkout(admin, reservation)
    data = dict(LoanDocument.objects.get().snapshot)
    original = PdfReader(str(ASSETS/'loan-template-example.pdf')).pages[0]
    data['notes'] = '<texto & observações>'
    filled = PdfReader(BytesIO(generate_pdf(data))).pages[0]
    assert [float(x) for x in filled.mediabox] == pytest.approx([float(x) for x in original.mediabox])
    assert ' '.join(filled.extract_text().split()).startswith(' '.join(original.extract_text().split()))
    assert '<texto & observações>' in filled.extract_text()
    # Os recursos originais (fontes, logos e rodapé) continuam na página.
    assert set(original['/Resources'].get('/XObject', {})) <= set(filled['/Resources'].get('/XObject', {}))
    data['notes'] = 'Observação extensa ' * 100
    with pytest.raises(ValidationError, match='excede o espaço'):
        generate_pdf(data)


@pytest.mark.parametrize('result', [
    SimpleNamespace(returncode=1, stdout=b''),
    SimpleNamespace(returncode=0, stdout=b'unknown response'),
])
def test_unknown_cups_result_does_not_claim_printed(queued, result):
    with patch('core.printing.subprocess.run', return_value=result) as run:
        assert process_one_print()
        assert not process_one_print()
        assert run.call_count == 1
    queued.refresh_from_db()
    assert queued.state == 'uncertain' and not queued.spool_id


def test_read_only_printer_check(settings):
    from django.core.management import call_command
    from django.core.management.base import CommandError
    settings.PRINT_QUEUE = 'informatica'
    out = __import__('io').StringIO()
    with patch('core.management.commands.check_printer.subprocess.run',
               return_value=SimpleNamespace(returncode=0)) as run:
        call_command('check_printer', stdout=out)
        assert run.call_args.args[0] == ['/usr/bin/lpstat', '-p', 'informatica']
        assert 'Nenhum documento foi enviado' in out.getvalue()
    settings.PRINT_QUEUE = 'informatica; comando'
    with patch('core.management.commands.check_printer.subprocess.run') as run:
        with pytest.raises(CommandError):
            call_command('check_printer')
        run.assert_not_called()
