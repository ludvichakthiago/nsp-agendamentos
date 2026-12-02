from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from core.authentication import CorporateBackend

class Command(BaseCommand):
    help = 'Prepara apenas os dois usuários fictícios; não cria reservas nem envia mensagens.'
    def handle(self, *args, **options):
        if settings.PRODUCTION or settings.AUTH_MODE != 'demo':
            raise CommandError('Defina explicitamente APP_ENV=development e AUTH_MODE=demo.')
        for account in ('usuario', 'administrador'):
            CorporateBackend().authenticate(None, demo_account=account)
        self.stdout.write('Contas fictícias disponíveis na tela de entrada. Nenhuma senha corporativa é utilizada.')
