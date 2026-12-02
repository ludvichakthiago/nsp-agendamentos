from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from core.services import earliest_pickup, period


class Command(BaseCommand):
    help = 'Mostra apenas relógio, fuso e antecedência; não exibe segredos nem altera reservas.'

    def add_arguments(self, parser):
        parser.add_argument('--pickup', help='Horário civil de São Paulo, por exemplo AAAA-MM-DDTHH:MM.')

    def handle(self, *args, **options):
        now = timezone.now()
        self.stdout.write(f'UTC: {now.isoformat()}')
        self.stdout.write(f'Fuso configurado: {settings.TIME_ZONE}')
        self.stdout.write(f'Horario local: {timezone.localtime(now).isoformat()}')
        self.stdout.write(f'Antecedencia minima em minutos: {settings.MIN_NOTICE_MINUTES}')
        self.stdout.write(f'Primeiro minuto permitido: {timezone.localtime(earliest_pickup(now)).isoformat()}')
        if options['pickup']:
            try:
                pickup = parse_datetime(options['pickup'])
            except (ValueError, TypeError):
                pickup = None
            if pickup is None or timezone.is_aware(pickup):
                raise CommandError('Informe a retirada sem offset no formato AAAA-MM-DDTHH:MM.')
            pickup = timezone.make_aware(pickup, timezone.get_default_timezone())
            try:
                period(pickup, pickup + timedelta(hours=1))
                self.stdout.write('Retirada informada atende a regra de antecedencia neste instante.')
            except ValidationError as exc:
                self.stdout.write('Retirada recusada: ' + ' '.join(exc.messages))
