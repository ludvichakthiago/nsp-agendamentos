"""Fila persistente: somente o worker fala com CUPS, nunca a requisição web.

Timeout ou reinício no meio do envio deixa resultado incerto. Não há repetição
automática: a fila pode ter aceitado o trabalho antes da conexão falhar.
"""
import os
import re
import subprocess
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction, connection
from django.utils import timezone
from .models import LoanDocument, PrintJob


def printing_available():
    return settings.PRINT_ENABLED and settings.AUTH_MODE != 'demo'


def validate_printing():
    if not printing_available():
        raise ValidationError('A impressão automática não está habilitada. Escolha não imprimir; o termo ficará disponível em PDF.')
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}', settings.PRINT_QUEUE):
        raise ValidationError('A fila de impressão precisa ser configurada pela TI.')


def create_document(reservation, movement, print_requested=False):
    from .loan_terms import term_snapshot, generate_pdf
    snapshot = term_snapshot(reservation, movement)
    document = LoanDocument.objects.create(movement=movement, snapshot=snapshot, pdf=generate_pdf(snapshot))
    if print_requested:
        validate_printing()
        PrintJob.objects.create(document=document, requested_by=movement.actor, queue=settings.PRINT_QUEUE)
    return document


@transaction.atomic
def request_print(actor, document_id, reason):
    from .services import admin_only, audit
    admin_only(actor)
    validate_printing()
    if not reason.strip():
        raise ValidationError('Informe o motivo da impressão ou reenvio.')
    document = LoanDocument.objects.select_for_update().get(pk=document_id)
    job = PrintJob.objects.filter(document=document).first()
    if job and job.state not in (PrintJob.State.FAILED, PrintJob.State.UNCERTAIN):
        raise ValidationError('Já existe um envio pendente ou aceito pela fila. Confira a impressora.')
    if job:
        job.state, job.queue, job.requested_by = PrintJob.State.PENDING, settings.PRINT_QUEUE, actor
        job.error_code, job.lease_until, job.spool_id = '', None, ''
        job.save()
    else:
        job = PrintJob.objects.create(document=document, requested_by=actor, queue=settings.PRINT_QUEUE)
    audit(actor, document, 'print_requested', {'job': job.pk, 'queue': job.queue}, reason)
    return job


def process_one_print():
    if not printing_available():
        return False
    now = timezone.now()
    with transaction.atomic():
        PrintJob.objects.filter(state=PrintJob.State.SUBMITTING, lease_until__lte=now).update(
            state=PrintJob.State.UNCERTAIN, error_code='worker_interrupted', lease_until=None, updated_at=now)
        qs = PrintJob.objects.filter(state=PrintJob.State.PENDING).order_by('pk')
        if connection.vendor == 'postgresql':
            qs = qs.select_for_update(skip_locked=True)
        else:
            qs = qs.select_for_update()
        job = qs.first()
        if not job:
            return False
        job.state = PrintJob.State.SUBMITTING
        job.lease_until = now + timedelta(seconds=settings.PRINT_LEASE_SECONDS)
        job.attempts += 1
        job.save()
    state, error, spool_id = PrintJob.State.FAILED, '', ''
    try:
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}', job.queue):
            error = 'invalid_queue'
        else:
            # stdin evita arquivo temporário com dados pessoais. Sem shell e sem
            # opções/comandos fornecidos pelo navegador. Nome do trabalho sem PII.
            result = subprocess.run([
                settings.PRINT_LP_PATH, '-d', job.queue, '-n', '1', '-o', 'media=A4',
                '-o', 'sides=one-sided', '-t', f'NSP-termo-{job.document_id}',
            ], input=bytes(job.document.pdf), capture_output=True, timeout=30,
                env={**os.environ, 'LC_ALL': 'C'}, check=False)
            match = re.search(rb'request id is ([A-Za-z0-9_.-]+-\d+)', result.stdout or b'')
            if result.returncode == 0 and match:
                state, spool_id = PrintJob.State.SUBMITTED, match[1].decode('ascii')
            else:
                # Até erros retornados pelo processo podem ocorrer após a aceitação.
                state, error = PrintJob.State.UNCERTAIN, 'cups_result_unconfirmed'
    except FileNotFoundError:
        error = 'cups_client_missing'
    except (PermissionError, OSError):
        error = 'cups_client_unavailable'
    except subprocess.TimeoutExpired:
        state, error = PrintJob.State.UNCERTAIN, 'cups_timeout'
    # Não expõe stdout/stderr nem o PDF nos logs.
    PrintJob.objects.filter(pk=job.pk, state=PrintJob.State.SUBMITTING).update(
        state=state, error_code=error, spool_id=spool_id, lease_until=None, updated_at=timezone.now())
    return True
