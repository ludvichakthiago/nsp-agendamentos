"""Consultas e exportacao de reservas; acesso autorizado pela view da TI."""
import csv
from datetime import datetime, time, timedelta
from django.db.models import Count, Q
from django.http import StreamingHttpResponse
from django.utils import timezone
from .models import Reservation


def reservations_for(data):
    start = timezone.make_aware(datetime.combine(data['start'], time.min))
    end = timezone.make_aware(datetime.combine(data['end'] + timedelta(days=1), time.min))
    qs = Reservation.objects.select_related('equipment', 'user').filter(starts_at__gte=start, starts_at__lt=end)
    if data.get('equipment'):
        qs = qs.filter(equipment=data['equipment'])
    if data.get('status'):
        qs = qs.filter(status=data['status'])
    if data.get('user'):
        qs = qs.filter(Q(responsible_name__icontains=data['user']) | Q(user__username__icontains=data['user']))
    if data.get('department'):
        qs = qs.filter(department__icontains=data['department'])
    if data.get('q'):
        term = data['q']
        match = Q(equipment__name__icontains=term) | Q(equipment__asset_tag__icontains=term)
        number = term.upper().removeprefix('RES-')
        if number.isascii() and number.isdigit() and len(number) < 15:
            match |= Q(pk=int(number))
        qs = qs.filter(match)
    return qs.order_by('-starts_at', '-pk')


def summaries(qs):
    overdue = Q(status='in_use', ends_at__lt=timezone.now())
    counts = {'total': Count('pk'), 'completed': Count('pk', filter=Q(status='completed')),
              'in_use': Count('pk', filter=Q(status='in_use')), 'overdue': Count('pk', filter=overdue)}
    return qs.aggregate(**counts), qs.order_by().values('equipment__name', 'equipment__asset_tag').annotate(
        **counts).order_by('equipment__name', 'equipment__asset_tag')


def csv_cell(value):
    text = '' if value is None else str(value)
    # Conteudo fornecido por usuarios nunca deve se tornar formula na planilha.
    if text.lstrip().startswith(('=', '+', '-', '@')) or text.startswith(('\t', '\r', '\n')):
        return "'" + text
    return text


def export_csv(qs, start, end):
    class Echo:
        def write(self, value):
            return value

    writer = csv.writer(Echo(), delimiter=';', quoting=csv.QUOTE_ALL)

    def local(value):
        return timezone.localtime(value).strftime('%d/%m/%Y %H:%M') if value else ''

    def rows():
        yield '\ufeff'
        yield writer.writerow(['Reserva', 'Equipamento', 'Patrimônio', 'Responsável', 'Departamento',
                               'Finalidade', 'Local de utilização', 'Retirada prevista', 'Devolução prevista',
                               'Status', 'Retirada efetiva', 'Devolução efetiva', 'Em atraso', 'Acessórios solicitados', 'Ramal'])
        for item in qs.iterator(chunk_size=500):
            yield writer.writerow([csv_cell(value) for value in [item.number, item.equipment.name,
                item.equipment.asset_tag, item.responsible_name, item.department, item.purpose,
                item.usage_location, local(item.starts_at), local(item.ends_at), item.get_status_display(),
                local(item.checked_out_at), local(item.returned_at), 'Sim' if item.overdue else 'Não', item.accessories_display, item.contact_extension]])

    response = StreamingHttpResponse(rows(), content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="reservas-{start.isoformat()}-a-{end.isoformat()}.csv"'
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
