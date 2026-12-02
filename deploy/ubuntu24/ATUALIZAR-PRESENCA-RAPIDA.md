# Presença rápida da equipe

Requer a atualização da equipe já instalada, com migração 0005. Atualiza a lista a cada **5 segundos** e controla cada documento/aba separadamente. Não é uma conexão de push em tempo real: usa consultas curtas para manter a implantação atual com Nginx e Waitress, sem novo serviço.

Ao fechar ou sair de uma página, o navegador tenta avisar o servidor usando `pagehide`/`sendBeacon`, com CSRF. A saída normalmente aparece na próxima consulta, em aproximadamente cinco segundos. Outra aba ou sessão conectada mantém o usuário online. Requisições atrasadas não reabrem um documento encerrado; restauração pelo histórico inicia nova identificação de documento.

Se o computador desligar abruptamente, cair a rede ou o navegador não enviar o aviso, o status expira após **75 segundos** sem comunicação, mais o intervalo de atualização de quem está vendo. Abas suspensas pelo navegador podem parecer offline mesmo ainda abertas. O navegador pode atrasar consultas em segundo plano. Nenhum mecanismo pode garantir detecção instantânea de desconexão sem prazo de segurança. Referências: [sendBeacon](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon) e [pagehide](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event).

IDs de aba não concedem acesso: o backend associa cada atualização à própria sessão autenticada e ao usuário autorizado pelo AD. Fotos, configuração dos integrantes e demais permissões permanecem iguais. Os registros de presença são temporários e vinculados às sessões, não um histórico de navegação.

## PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-presenca-rapida-update.tar.gz" "PROJECT_DIR\dist\hnsp-presenca-rapida-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## PuTTY

```bash
cd /tmp
sha256sum -c hnsp-presenca-rapida-update.tar.gz.sha256
```

Após `OK`, um comando por vez; pare se ocorrer erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-presenca-rapida-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-presenca-rapida-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp config/settings.py core/models.py core/views.py core/presence.py static/presence.js
sudo tar -xzf /tmp/hnsp-presenca-rapida-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
```

Existe migração **0006**. Não há nova dependência nem alteração de Nginx ou variáveis de ambiente. Todos devem atualizar as abas com Ctrl+F5: abas com o script anterior continuarão usando o comportamento anterior até atualizar ou expirar.

## Conferência

Abra duas abas com uma conta da lista e observe de outra sessão da TI. Feche uma: deve continuar online. Feche a última: deve aparecer offline na próxima atualização se o aviso chegar. Repita após recarregar a página e ao voltar pelo histórico. Teste queda de rede aguardando a expiração. Não exige envio ao Slack.

## Recuar esta atualização

Pare os serviços. Antes de restaurar os fontes anteriores, é preciso apagar somente o estado temporário de presença e reverter a migração; podem existir várias abas por sessão e a migração antiga exige uma única linha. Com o código novo ainda instalado:

```bash
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py shell -c 'from core.models import Presence; Presence.objects.all().delete()'
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate core 0005
```

Depois restaure o backup de fontes, publique os estáticos e reinicie os serviços. Essa limpeza afeta somente indicadores de presença, que serão recriados ao usar o site; não apaga contas, fotos ou reservas. Guarde o backup do banco para recuperação integral, considerando alterações posteriores antes de restaurá-lo.
