import json
from urllib.request import Request, urlopen
from urllib.error import URLError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Valida o token com auth.test, sem enviar mensagens e sem mostrar a credencial.'

    def handle(self, *args, **options):
        if not settings.SLACK_BOT_TOKEN:
            raise CommandError('Configure SLACK_BOT_TOKEN diretamente no arquivo de ambiente do servidor.')
        if not settings.SLACK_CHANNEL_ID:
            raise CommandError('Configure SLACK_CHANNEL_ID para o canal autorizado da TI.')
        request = Request('https://slack.com/api/auth.test', data=b'', headers={
            'Authorization': f'Bearer {settings.SLACK_BOT_TOKEN}',
            'Content-Type': 'application/x-www-form-urlencoded'})
        try:
            with urlopen(request, timeout=15) as response:
                result = json.loads(response.read(65536))
        except (URLError, OSError, ValueError):
            raise CommandError('Não foi possível validar o token. Confira conexão HTTPS, proxy e configuração do Slack.') from None
        if not result.get('ok') or not result.get('bot_id'):
            raise CommandError('Slack não aceitou um token de bot válido. Confira o Bot User OAuth Token e a instalação do aplicativo.')
        self.stdout.write('Token de bot aceito pelo Slack. Nenhuma mensagem foi enviada.')
        self.stdout.write('Este teste não confirma chat:write nem a participação do bot no canal. Valide esses pontos antes de habilitar envios.')
