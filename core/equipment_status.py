"""Status público dos cards; não expõe pessoas ou dados privados de reservas."""
from collections import defaultdict
from datetime import timedelta
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from .models import Reservation, Occupancy


def with_live_status(equipment, now=None):
    now = now or timezone.now()
    items = list(equipment)
    ids = [item.pk for item in items]
    preparation = timedelta(minutes=settings.PREPARATION_MINUTES)
    bookings, blocks, intervals = defaultdict(list), defaultdict(list), defaultdict(list)
    # Consultas em lote, sem nomes, finalidades, ramais ou locais dos responsáveis.
    reservations = Reservation.objects.filter(equipment_id__in=ids).filter(
        Q(status='in_use') | Q(status='confirmed', ends_at__gt=now-preparation) |
        Q(status='completed', returned_at__gt=now-preparation)
    ).values('equipment_id', 'status', 'starts_at', 'ends_at', 'returned_at')
    for row in reservations:
        key = row['equipment_id']
        bookings[key].append(row)
        if row['status'] == 'completed':
            start = row['returned_at']
            end = min(row['ends_at']+preparation, start+preparation)
        else:
            start, end = row['starts_at'], row['ends_at']+preparation
        if end > now:
            intervals[key].append((start, end))
    for row in Occupancy.objects.filter(equipment_id__in=ids, active=True,
            reservation__isnull=True, ends_at__gt=now).values('equipment_id', 'starts_at', 'ends_at'):
        blocks[row['equipment_id']].append(row)
        intervals[row['equipment_id']].append((row['starts_at'], row['ends_at']))

    def free_after(key, candidate):
        # Reservas consecutivas e manutenção podem prolongar a previsão.
        for start, end in sorted(intervals[key]):
            if start <= candidate < end:
                candidate = end
        return candidate

    for item in items:
        key = item.pk
        loan = next((row for row in bookings[key] if row['status'] == 'in_use'), None)
        maintenance = any(row['starts_at'] <= now < row['ends_at'] for row in blocks[key])
        ready = any(row['status'] == 'confirmed' and row['starts_at'] <= now < row['ends_at']
                    for row in bookings[key])
        item.available_at = None
        item.live_overdue = False
        if loan:
            item.live_status, item.live_label = 'in-use', 'Em uso'
            item.live_overdue = loan['ends_at'] <= now
            if not item.live_overdue and item.status == 'active':
                item.available_at = free_after(key, loan['ends_at']+preparation)
        elif item.status == 'maintenance' or maintenance:
            item.live_status, item.live_label = 'maintenance', 'Em manutenção'
        elif item.status != 'active':
            item.live_status, item.live_label = 'inactive', 'Indisponível'
        elif ready:
            item.live_status, item.live_label = 'ready', 'Pronto para retirada'
        elif any(start <= now < end for start, end in intervals[key]):
            item.live_status, item.live_label = 'preparation', 'Indisponível no momento'
            item.available_at = free_after(key, now)
        else:
            item.live_status, item.live_label = 'available', 'Disponível'
    return items
