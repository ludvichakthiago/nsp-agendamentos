# Layout das notificações do Slack

Confirmação, alteração, cancelamento e lembretes usam título com ícone, equipamento e patrimônio, número, responsável, datas em campos lado a lado, local e botão **Ver reserva**. O lembrete de devolução mostra a devolução primeiro. Horários usam Brasília; o Slack adapta a apresentação dos campos conforme o dispositivo. Dados livres ficam em texto simples para impedir interpretação como marcações e menções. O texto alternativo completo atende notificações e leitores de tela.

A tela de teste manual continua enviando o texto digitado, sem criar dados de reserva. Para conferir o novo cartão, crie uma reserva de teste autorizada. Mensagens antigas no Slack não são editadas. Não há alteração do e-mail, esquema do banco, dependências ou arquivos estáticos.

Requer a atualização anterior do Slack instalada. No PowerShell:

```powershell
scp "PROJECT_DIR\dist\hnsp-layout-slack-update.tar.gz" "PROJECT_DIR\dist\hnsp-layout-slack-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

No PuTTY:

```bash
cd /tmp
sha256sum -c hnsp-layout-slack-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez, parando se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-layout-slack-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp core/notifications.py
sudo tar -xzf /tmp/hnsp-layout-slack-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo systemctl restart hnsp-web hnsp-worker
```

Não precisa executar `collectstatic`. Nenhuma credencial é incluída neste pacote. O link usa `APP_URL` do servidor e exige acesso à rede interna. O botão apenas abre a reserva, sem executar alterações nela.

Para editar depois: `render_slack_blocks()` em `core/notifications.py` controla o cartão; `render_message()` controla o texto do e-mail e o texto alternativo do Slack. O teste manual usa `send_slack_text()` sem blocos de reserva.
