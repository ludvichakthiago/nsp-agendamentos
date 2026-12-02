# Slack: confirmação e lembrete de devolução

O padrão passa a ser lembrete uma hora antes da **devolução prevista**, inclusive após registrar a retirada. Alterações reagendam; cancelamento, não retirada e devolução física cancelam a pendência. Horários das mensagens usam Brasília. A confirmação é enfileirada na mesma transação da reserva e enviada pelo worker após o commit.

## 1. Preparar o aplicativo no Slack

1. Acesse https://api.slack.com/apps e crie um aplicativo, opção **From scratch**, no workspace da empresa.
2. Em **OAuth & Permissions**, adicione **Bot Token Scopes → chat:write**.
3. Use **Install to Workspace** e autorize conforme a política da empresa.
4. Guarde o **Bot User OAuth Token** somente no servidor. Não envie pelo chat nem por captura de tela.
5. Convide o bot para o canal autorizado da TI e copie o **ID do canal** nos detalhes do canal. Não use o nome com `#`.

O servidor precisa de saída HTTPS na porta 443 para `slack.com`. Não precisa publicar a aplicação na internet, abrir uma porta de entrada para o Slack ou configurar webhook. O bot publica no canal configurado; não envia mensagens diretas nem presume vínculo entre Slack e AD.

Referências oficiais: [configuração do app](https://docs.slack.dev/app-management/quickstart-app-settings/), [auth.test](https://docs.slack.dev/reference/methods/auth.test/), [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/).

## 2. Transferir a atualização

No **PowerShell do Windows**:

```powershell
scp "PROJECT_DIR\dist\hnsp-slack-devolucao-update.tar.gz" "PROJECT_DIR\dist\hnsp-slack-devolucao-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

No **PuTTY**, um comando por vez; pare se houver erro:

```bash
cd /tmp
sha256sum -c hnsp-slack-devolucao-update.tar.gz.sha256
```

Após aparecer `OK`:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-slack-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp config/settings.py core/notifications.py core/services.py core/models.py
sudo tar -xzf /tmp/hnsp-slack-devolucao-update.tar.gz -C /opt
sudo nano /etc/hnsp/hnsp.env
```

## 3. Configurar sem enviar mensagens

No arquivo existente, ajuste as linhas abaixo, sem duplicar variáveis. Substitua os valores entre `<...>` diretamente no servidor. Preserve banco, LDAP e demais configurações:

```dotenv
SLACK_ENABLED=true
SLACK_BOT_TOKEN=<token de bot preenchido somente no servidor>
SLACK_CHANNEL_ID=<ID do canal autorizado>
EMAIL_ENABLED=false
REMINDER_TARGET=return
ALLOW_EXTERNAL_SEND=false
```

`EMAIL_ENABLED=false` corresponde a usar somente Slack. Se quiser os dois canais, configure SMTP antes de habilitar e-mail. O endereço `APP_URL` já configurado deve continuar apontando para `http://192.0.2.40:8082`.

Salve com Ctrl+O, Enter e Ctrl+X. Execute:

```bash
sudo chown root:hnsp /etc/hnsp/hnsp.env
sudo chmod 0640 /etc/hnsp/hnsp.env
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check_slack
```

`check_slack` consulta `auth.test`: valida o token de bot sem publicar mensagem ou mostrar a credencial. Não confirma permissão `chat:write` nem participação no canal; confira esses pontos no Slack.

## 4. Habilitar os envios autorizados

Com o canal e o teste real autorizados pela TI, edite novamente o arquivo e altere **somente** `ALLOW_EXTERNAL_SEND=true`. Ainda com o worker parado, sincronize os lembretes e reinicie:

```bash
sudo nano /etc/hnsp/hnsp.env
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py sync_reminders
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl status hnsp-web hnsp-worker --no-pager
```

A sincronização não envia mensagens e não cria confirmações retroativas. Cria lembretes para reservas confirmadas ou em uso cuja devolução esteja a mais de uma hora; substitui lembretes antigos de retirada. O worker passa a processar as pendências após reiniciar. Pendências válidas já existentes também podem ser enviadas.

Crie uma reserva de teste autorizada e confira a confirmação no canal. Em **Notificações**, verifique o lembrete pendente com horário igual à devolução menos uma hora. Confirme seu recebimento no horário e teste cancelamento/prorrogação. Só essa validação real confirma a integração com o workspace da empresa.

## Operação e limites

- Não há migração de banco, novas dependências ou mudança de arquivos estáticos nesta atualização; não precisa executar `collectstatic`.
- Se faltar até uma hora para a devolução no momento do agendamento, não se cria lembrete retroativo; a confirmação continua sendo enviada.
- Uma reserva com retirada próxima ainda recebe lembrete se sua devolução estiver a mais de uma hora.
- O lembrete de devolução vale para reservas confirmadas e em uso; não pressupõe retirada física automática.
- `REMINDER_TARGET=pickup` permite manter o comportamento anterior. O padrão agora é `return`; não envia os dois lembretes ao mesmo tempo.
- A fila sobrevive a reinícios, revalida a reserva antes de enviar e registra falhas no painel. Falha do Slack não impede a reserva.
- Limites do Slack respeitam `Retry-After`, com tentativas limitadas. Há deduplicação local; uma interrupção após aceitação pelo Slack e antes do registro local ainda pode causar repetição. Não há garantia absoluta de entrega exatamente uma vez.
- Registros simulados não são enviados automaticamente ao habilitar o canal. Não execute o worker com `ALLOW_EXTERNAL_SEND=false` esperando que esses eventos sejam reenviados depois.
- Para apenas reiniciar serviços no futuro: `sudo systemctl restart hnsp-web hnsp-worker` ou `sudo reiniciar-hnsp`, se o atalho estiver instalado.

Para retornar à versão anterior, pare os dois serviços, restaure o backup de fontes criado acima e configure `REMINDER_TARGET=pickup`; execute `sync_reminders` antes de reiniciar. A configuração de segredos não faz parte do pacote nem do backup de fontes.
