from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Reservation, Equipment
from core.services import release_returned_occupancy


class Command(BaseCommand):
    help = 'Libera bloqueios remanescentes de devoluções efetivamente registradas, sem alterar o histórico.'

    def handle(self, *args, **options):
        identifiers = Reservation.objects.filter(status='completed', returned_at__isnull=False,
            occupancy__active=True).values_list('pk', flat=True)
        changed = 0
        for pk in identifiers.iterator(chunk_size=100):
            with transaction.atomic():
                reservation = Reservation.objects.select_for_update().get(pk=pk)
                Equipment.objects.select_for_update().get(pk=reservation.equipment_id)
                changed += int(release_returned_occupancy(reservation))
        self.stdout.write(f'Bloqueios de devoluções ajustados: {changed}. Reservas e histórico preservados. Nenhuma notificação enviada.')
