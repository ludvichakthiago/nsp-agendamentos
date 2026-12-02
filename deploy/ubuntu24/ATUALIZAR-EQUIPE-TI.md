# Equipe online e organização da navegação

Pacote cumulativo: inclui foto/nome de exibição, posição do tema/logout, teste manual e cartão do Slack, além da presença da equipe e do novo menu. Se a atualização de perfil ainda não foi instalada, aplique somente este pacote. Requer a instalação-base do HNSP e a configuração de Slack já existente. Não altera segredos ou cria contas do AD.

## Novidades

- **Equipamentos → Manutenção**: o bloqueio de manutenção fica como subaba do catálogo. A URL antiga continua funcionando.
- **Central de avisos**: reúne Notificações e Teste do Slack, com subabas e links reais.
- A lateral exclusiva da TI mostra `demo.admin1`, `demo.admin2`, `demo.admin3` e `demo.admin4`, com avatar redondo, nome de exibição e status textual. Verde = online; cinza = offline.
- O perfil precisa existir após o primeiro login LDAP para carregar a foto. Contas ainda ausentes aparecem com login e inicial. Não são criadas contas fictícias para esses nomes nem concedidas permissões por constarem na lista.
- A foto/nome local fica visível aos demais administradores na equipe. A imagem é servida por rota autenticada e restrita aos integrantes configurados, ativos e com perfil de TI.

## Como a presença funciona

Cada página da TI faz um POST autenticado e protegido por CSRF a cada **5 segundos**. O backend registra a hora do servidor e associa exclusivamente a sessão do solicitante. Não aceita usuário, horário ou status enviado pelo navegador. Não usa WebSocket nem serviço externo.

O status é online se houver pelo menos uma sessão não expirada com comunicação nos últimos **75 segundos**. Fechar a página não invalida a sessão imediatamente: o navegador tenta avisar o fechamento da aba para indicar offline na próxima atualização; sem esse aviso, fica offline após 75 segundos sem comunicação, mais o intervalo de atualização da tela de quem está vendo. Fechar uma aba não derruba outra; sair de uma sessão preserva outra sessão ativa. Logout exclui o registro da sessão encerrada. Suspensão, economia de energia, abas congeladas ou perda de rede podem causar offline mesmo com uma aba aberta. Não representa presença no Windows, Slack ou AD.

Se o navegador não conseguir consultar o backend, a lista fica cinza com **Sem atualização**, em vez de afirmar que os colegas saíram. A revalidação LDAP e a expiração da sessão continuam valendo. Colaboradores não recebem a lista nem podem acessar presença/fotos da equipe pelo backend.

Opcionalmente ajuste a lista no arquivo de ambiente:

```dotenv
TI_PRESENCE_USERS=demo.admin1,demo.admin2,demo.admin3,demo.admin4
```

Já é o padrão; não precisa adicionar se esses são os logins corretos. A lista apenas escolhe quem aparece. O AD continua definindo quem é administrador. A limpeza padrão `manage.py clearsessions` também remove presenças de sessões expiradas; mantenha-a na rotina de manutenção do Django. Não são gravados históricos de atividade nem registros de auditoria a cada atualização de presença.

## Transferir no PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-equipe-ti-update.tar.gz" "PROJECT_DIR\dist\hnsp-equipe-ti-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Instalar no PuTTY

```bash
cd /tmp
sha256sum -c hnsp-equipe-ti-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez e pare se ocorrer erro. O PostgreSQL deste servidor usa a porta **5433**:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-equipe-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-equipe-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-equipe-ti-update.tar.gz -C /opt
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl status hnsp-web hnsp-worker --no-pager
```

Inclui as migrações **0004** (preferências/foto) e **0005** (presença por sessão) e **0006** (presença por aba). O Django ignora as que já tiverem sido aplicadas. A dependência Pillow é usada para validar fotos; pip precisa de acesso ao repositório de pacotes. Não precisa alterar Nginx, LDAP, banco ou token do Slack no ambiente.

## Validação após Ctrl+F5

1. Entre com um dos quatro usuários, já autorizado pelo grupo de TI no AD. Em outra sessão da TI, confira o indicador verde após a atualização.
2. Salve foto e nome no perfil e confira a lista da equipe. Sem foto, aparece a inicial.
3. Feche todas as abas dessa conta e aguarde a expiração; confira o indicador cinza. Faça também logout explícito e teste múltiplas sessões.
4. Confira Catálogo/Manutenção e Central de avisos/Notificações/Teste do Slack.
5. Com colaborador, confirme ausência do painel e acesso negado às rotas administrativas.

Os testes locais usam contas fictícias e mocks; a validação de presença das quatro contas reais deve ocorrer no servidor após a instalação.

## Recuperação

Para recuar o código, pare os serviços, restaure o backup de fontes e publique novamente os estáticos antes de reiniciar. Os campos/tabela adicionados podem permanecer no banco sem interferir no código anterior. Guarde o backup PostgreSQL; uma restauração integral substitui também reservas e alterações feitas depois dele, portanto siga a política de restauração documentada.
