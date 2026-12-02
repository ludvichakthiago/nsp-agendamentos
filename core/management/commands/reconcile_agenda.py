from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Equipment
from core.services import reconcile_equipment_agenda


class Command(BaseCommand):
    help = 'Corrige bloqueios de reservas canceladas, não retiradas ou efetivamente devolvidas.'

    def handle(self, *args, **options):
        ids = Equipment.objects.filter(occupancies__active=True,
            occupancies__reservation__status__in=['cancelled', 'no_show', 'completed']).values_list('pk', flat=True).distinct()
        changed = 0
        for pk in ids.iterator(chunk_size=100):
            with transaction.atomic():
                equipment = Equipment.objects.select_for_update().get(pk=pk)
                changed += reconcile_equipment_agenda(equipment)
        self.stdout.write(f'Bloqueios corrigidos: {changed}. Reservas válidas, histórico e manutenção preservados. Nenhuma mensagem enviada.')
