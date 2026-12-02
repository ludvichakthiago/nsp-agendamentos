"""Consulta a fila CUPS sem enviar documento ou página de teste."""
import re
import subprocess
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Confere se a fila configurada existe no CUPS, sem imprimir.'

    def handle(self, *args, **options):
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}', settings.PRINT_QUEUE):
            raise CommandError('PRINT_QUEUE inválido.')
        try:
            result = subprocess.run(['/usr/bin/lpstat', '-p', settings.PRINT_QUEUE],
                capture_output=True, timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise CommandError('Não foi possível consultar CUPS. Verifique cups-client e o serviço cups.') from None
        if result.returncode:
            raise CommandError('A fila configurada não foi encontrada ou CUPS não está acessível.')
        self.stdout.write('Fila encontrada no CUPS. Nenhum documento foi enviado.')
        self.stdout.write('Isso não confirma driver, conectividade com a impressora ou saída do papel.')
        self.stdout.write('Impressão automática ' + ('habilitada.' if settings.PRINT_ENABLED else 'desabilitada.'))
