# Atualização: acessórios na reserva

No formulário de reserva de ambos os perfis, selecione Cabo HDMI, Mouse e/ou Outro. Nenhuma opção é obrigatória. Outro revela uma descrição opcional de até 500 caracteres; ao desmarcá-lo, a descrição não será salva. As opções são solicitações à TI, sem controle de estoque próprio dos acessórios.

As informações são preservadas na confirmação, edição, detalhes, auditoria, CSV e notificações SMTP/Slack já habilitadas. Nenhum envio real é feito durante a atualização. Reservas anteriores começam sem acessórios. Migração nova: core/0010_reservation_accessories.py. Também corrigido o formato dos campos ocultos de data/hora na confirmação.

Pacote completo e cumulativo. Os dados e a configuração /etc/hnsp/hnsp.env são preservados. Siga um comando de cada vez, pare se houver erro e mantenha os backups. Não basta reiniciar: é necessário extrair, migrar e coletar os estáticos.

## Windows - PowerShell

```powershell
scp "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz" "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Servidor - PuTTY

Confira o checksum. Continue somente depois de OK:

```bash
cd /tmp
sha256sum -c hnsp-ubuntu24-8082.tar.gz.sha256
```

Execute um comando por vez e pare se houver erro. /opt/hnsp continua apontando para /dados/hnsp/app. O banco continua usando o socket Unix na porta 5433.

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o postgres -g postgres -m 0700 /dados/hnsp/backups
sudo -u postgres pg_dump -h /var/run/postgresql -p 5433 -Fc -f /dados/hnsp/backups/antes-acessorios-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /dados/hnsp/backups/fontes
sudo tar -czf /dados/hnsp/backups/fontes/antes-acessorios-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-ubuntu24-8082.tar.gz --strip-components=1 -C /opt/hnsp
sudo rm -f -- /opt/hnsp/core/team_chat.py /opt/hnsp/static/team-chat.js /opt/hnsp/static/team-chat.css /opt/hnsp/templates/includes/team_chat.html /opt/hnsp/tests/test_team_chat.py
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl is-active hnsp-web hnsp-worker
```

A remocao explicita acima e apenas do chat de teste ja desativado. Nenhuma reserva, mensagem historica, foto, configuracao real ou backup e apagado.

Use Ctrl+F5. Crie uma reserva sem acessórios; depois teste HDMI e Mouse juntos, Outro com e sem descrição, a confirmação e a edição. Confira os detalhes como TI.

Para recuar, pare os serviços e restaure os fontes do backup, colete os estáticos e reinicie. As novas colunas têm padrões no banco e podem permanecer ao executar o código anterior; não reverta a migração sem avaliar as solicitações de acessórios salvas. Não restaure o banco inteiro se já houver reservas novas sem antes conciliá-las.
