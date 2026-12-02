from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Reservation
from core.notifications import schedule_reminder


class Command(BaseCommand):
    help = 'Sincroniza lembretes de reservas abertas; não cria confirmações retroativas nem chama os provedores.'

    def handle(self, *args, **options):
        assessed, created = 0, 0
        identifiers = Reservation.objects.filter(status__in=['confirmed', 'in_use']).values_list('pk', flat=True)
        for pk in identifiers.iterator(chunk_size=100):
            with transaction.atomic():
                reservation = Reservation.objects.select_for_update().get(pk=pk)
                created += schedule_reminder(reservation)
                assessed += 1
        self.stdout.write(f'Reservas avaliadas: {assessed}. Lembretes novos: {created}. Nenhum envio foi executado por este comando.')
