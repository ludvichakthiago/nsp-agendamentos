# Teste manual de envio ao Slack

Requer a atualização anterior do Slack já instalada. Adiciona o menu **Teste do Slack** somente para TI. Não há migração ou novas dependências. Reutiliza token e canal existentes, sem permitir alteração deles pelo navegador.

No PowerShell:

```powershell
scp "PROJECT_DIR\dist\hnsp-teste-slack-update.tar.gz" "PROJECT_DIR\dist\hnsp-teste-slack-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

No PuTTY:

```bash
cd /tmp
sha256sum -c hnsp-teste-slack-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez, parando se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-teste-slack-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp config/urls.py core/views.py core/forms.py core/models.py core/notifications.py templates/base.html
sudo tar -xzf /tmp/hnsp-teste-slack-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo systemctl restart hnsp-web hnsp-worker
```

Atualize com Ctrl+F5. Abra **Administração · TI → Teste do Slack**, escreva a mensagem, marque a confirmação de envio real e clique em **Enviar teste ao Slack**. Exige `SLACK_ENABLED=true`, `ALLOW_EXTERNAL_SEND=true`, token e canal configurados. Não executa `collectstatic`, pois este pacote não altera estáticos.

O teste usa o mesmo adaptador das notificações, mas envia diretamente, com timeout de 15 segundos, sem depender do worker. Não cria reservas, nem tenta reenviar automaticamente. É limitado a um teste por minuto por administrador. Token assinado com validade de 15 minutos e bloqueio no banco impedem reprocessar o mesmo formulário. O resultado é registrado no histórico com autor, horário, quantidade de caracteres e código sanitizado; o texto não é armazenado na auditoria. O Slack recebe o texto e o nome do administrador, identificados como teste manual.

Sucesso significa aceitação pela API; confira o recebimento no canal. Timeout pode ocorrer depois de o Slack aceitar a mensagem: verifique o canal antes de iniciar novo teste. Esta tela valida o envio direto, não o agendamento de lembretes pelo worker. Nenhuma mensagem real foi enviada durante os testes automatizados.
