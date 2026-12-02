import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from core.notifications import process_one
from core.printing import process_one_print

class Command(BaseCommand):
    help = 'Processa avisos (ALLOW_EXTERNAL_SEND) e termos (PRINT_ENABLED), em canais independentes.'
    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='Processa até 100 pendências e encerra.')
    def handle(self, *args, **options):
        count = 0
        try:
            while True:
                close_old_connections()
                notified = process_one()
                printed = process_one_print()
                processed = notified or printed
                if processed:
                    count += 1
                if options['once'] and (not processed or count >= 100):
                    self.stdout.write(f'Processadas: {count}. Consulte o painel para resultados por canal.')
                    return
                if not processed:
                    time.sleep(5)
        except KeyboardInterrupt:
            self.stdout.write('Processamento encerrado; pendências permanecem no banco.')
