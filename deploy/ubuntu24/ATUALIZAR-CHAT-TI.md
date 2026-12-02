# Sala da TI — chat flutuante

Botão redondo com o símbolo HNSP, no canto inferior direito. Abre uma única conversa compartilhada entre `demo.admin1`, `demo.admin2`, `demo.admin3` e `demo.admin4`. A sala é interna do HNSP, sem envio ou leitura no Slack.

## Acesso e funcionamento

- É preciso estar autenticado, ativo, autorizado como TI pelo AD **e** constar em `TI_CHAT_USERS`. Outros administradores e colaboradores não recebem o botão e têm as rotas bloqueadas no backend. Nenhum usuário é criado ou promovido pela lista.
- O padrão já contém os quatro logins. A lista do chat é separada da lista de presença para evitar ampliar o chat ao mudar a visualização da equipe. Configuração opcional: `TI_CHAT_USERS=demo.admin1,demo.admin2,demo.admin3,demo.admin4`.
- Apenas uma sala existe, com restrição no banco. O navegador não escolhe sala nem autor da mensagem.
- Mensagens de texto até 2.000 caracteres, com nome, avatar e data em Brasília. Enter envia; Shift+Enter quebra a linha. Escape fecha e devolve o foco ao botão.
- Histórico persistido no PostgreSQL, incluído no backup/restauração do banco. As últimas 50 mensagens carregam primeiro; use **Carregar mensagens anteriores** para consultar as anteriores.
- Atualização a cada cinco segundos, sem WebSocket, serviço adicional ou alteração de Nginx. Não é push instantâneo. O contador de não lidas é individual e persistido; abrir e visualizar o fim da conversa marca o histórico como lido.
- O envio tem CSRF, limitação de uma mensagem por segundo por autor e identificador único para repetir uma tentativa sem duplicar. O texto é tratado como texto, sem executar HTML, scripts ou menções. O autor é sempre a conta autenticada.
- A sala serializa gravações concorrentes para manter a paginação consistente. Mensagens não são colocadas na fila SMTP/Slack.
- Se o envio não for confirmado, o campo mantém o texto. Repetir o envio do mesmo texto sem recarregar a página reutiliza a identificação da tentativa. Uma nova página não preserva rascunhos.
- Esta versão não inclui anexos, edição, exclusão, indicador de digitação, áudio ou notificações do sistema operacional. O histórico permanece no banco sem exclusão automática; aplique a política interna de retenção e backup da empresa.
- Fotos e nomes usam os perfis locais. O indicador de presença da lateral continua funcionando separadamente. Em produção, valide com as quatro contas reais; os testes de desenvolvimento usam somente contas e mensagens fictícias locais.

## Transferir — PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-chat-ti-update.tar.gz" "PROJECT_DIR\dist\hnsp-chat-ti-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Instalar — PuTTY

Requer a atualização de Equipe da TI já instalada (migrações até 0005). O pacote inclui também presença rápida (0006), caso ainda não tenha aplicado; a migração 0007 cria a sala, mensagens e marcadores de leitura. Não há nova dependência ou integração externa.

```bash
cd /tmp
sha256sum -c hnsp-chat-ti-update.tar.gz.sha256
```

Após `OK`, um comando por vez, parando se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-chat-ti-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-chat-ti-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp config core templates/base.html static
sudo tar -xzf /tmp/hnsp-chat-ti-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl status hnsp-web hnsp-worker --no-pager
```

Depois de Ctrl+F5, entre com um dos quatro logins da TI e abra o símbolo no canto inferior direito. Confira recebimento em outra conta autorizada, persistência após recarregar, contador de não lidas e acesso negado com colaborador ou administrador fora da lista.

## Recuperação

Para recuar o código, pare os serviços, restaure o backup de fontes, publique os estáticos e reinicie. As tabelas do chat podem permanecer sem afetar o código anterior, preservando a conversa. Não reverta a migração 0007 apenas para recuar o código: sua reversão exclui as tabelas e o histórico. Se também precisar reverter presença rápida, siga o procedimento específico dessa atualização. Guarde o backup PostgreSQL e considere alterações posteriores antes de uma restauração integral.
