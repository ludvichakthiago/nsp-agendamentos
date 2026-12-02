# Implantação interna, atualização, backup e restauração

## Ambiente alvo

Servidor Linux interno com Docker Engine e Compose, DNS interno e certificado HTTPS emitido por CA confiável nos dispositivos da empresa. A aplicação não exige publicação na internet. Libere apenas o acesso de saída necessário a LDAPS, SMTP e Slack; o banco não possui porta publicada no Compose.

Compose define PostgreSQL 17, migração como tarefa separada, web Waitress, worker supervisionado e proxy Nginx. WhiteNoise atende os estáticos incluídos na imagem. A homologação dos containers ainda não foi executada nesta máquina, que não possui Docker. Para produção, registre os digests das imagens homologadas e atualize-os deliberadamente junto com os patches de segurança.

## Preparar a implantação

1. Transfira o código para diretório exclusivo do servidor, por exemplo `/srv/reserva`.
2. Copie `.env.example` para `.env`, com acesso apenas à conta de implantação. Não copie `.env.demo.example` nem o banco demonstrativo.
3. Defina `APP_ENV=production`, `AUTH_MODE=ldap`, `DATABASE_ENGINE=postgresql`.
4. Gere chave aleatória exclusiva de pelo menos 50 caracteres para `SECRET_KEY` e senha exclusiva para o banco usando o gerenciador de segredos da empresa. Preencha esses valores apenas no ambiente protegido.
5. Configure `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, AD, `APP_URL=https://<hostname-interno>` e `ALLOWED_HOSTS=<hostname-interno>`. Configure `CSRF_TRUSTED_ORIGINS` com a origem HTTPS se a topologia exigir. O Compose define `POSTGRES_HOST=db`.
6. Coloque certificado e chave HTTPS em `deploy/tls/fullchain.pem` e `deploy/tls/privkey.pem`. Esses arquivos são ignorados pelo Git. Restrinja acesso à chave privada.
7. Se o AD usar CA privada, coloque a cadeia pública em `deploy/ca/ad-ca.pem` e configure `LDAP_CA_FILE=/app/ca/ad-ca.pem`. Não desabilite validação de certificado.
8. Configure o local real de retirada dos quatro equipamentos pelo painel antes da operação.
9. Mantenha `ALLOW_EXTERNAL_SEND=false` durante a primeira conferência. Canais e envio real só devem ser liberados depois de configuração e autorização de homologação.

Comandos no servidor Linux, a partir da raiz do projeto:

```sh
docker compose build
docker compose up -d
docker compose ps
docker compose logs --tail=50 migrate web worker
docker compose exec web python manage.py check --deploy
```

O web e o worker aguardam a conclusão bem-sucedida das migrações. Verifique o resultado do serviço `migrate`; não ignore migração incompleta. Na primeira implantação, o dono do banco precisa poder criar `btree_gist`. Em ambiente com DBA, peça a criação da extensão e a aplicação das migrações por uma conta de implantação; depois use conta de execução com somente os privilégios necessários às tabelas e sequências.

O perfil padrão de produção usa HTTPS. Há um perfil HTTP interno explicitamente solicitado para Ubuntu/porta 8082, documentado em `deploy/ubuntu24/LEIA-ME.md`, com `HTTPS_ENABLED=false`; ele não criptografa o trecho navegador-servidor. O Nginx sobrescreve `X-Forwarded-Proto` e a aplicação confia nele **apenas porque o backend não está publicado diretamente**. Não habilite `TRUST_PROXY_HTTPS` se clientes puderem alcançar o backend por outra rota. Restrinja a entrada à rede interna/VPN segundo as políticas da empresa.

HSTS é habilitado em produção. Preload público permanece desabilitado por se tratar de domínio interno; por essa razão, o aviso Django `security.W021` é intencionalmente silenciado. Os demais avisos de implantação continuam ativos.

## Execução sem Docker

É possível usar Python 3.12+, PostgreSQL 17+ e Waitress diretamente em Linux ou Windows. Aplique as migrações, execute `collectstatic`, configure HTTPS em um proxy confiável e supervisione estes processos com systemd ou serviço Windows gerenciado pela TI:

```sh
python manage.py migrate --noinput
python manage.py collectstatic --noinput
waitress-serve --listen=127.0.0.1:8000 --threads=8 config.wsgi:application
python manage.py process_notifications
```

Não use `runserver` em produção. O worker deve usar exatamente o mesmo banco e configuração de canais do web. Alternativa: executar `process_notifications --once` a cada minuto pelo agendador do sistema. Cada execução é limitada a 100 pendências; monitore backlog se escolher essa alternativa.

## Atualização

1. Valide a versão candidata em homologação com a suíte PostgreSQL e um backup restaurado.
2. Faça backup e guarde a versão anterior da aplicação.
3. Ative uma janela de manutenção no proxy e pare web/worker para evitar gravações durante migrações incompatíveis.
4. Construa a nova imagem e execute `docker compose run --rm migrate`.
5. Suba web, worker e proxy; valide login AD, calendário, CRUD e backlog.
6. Retire a janela de manutenção e monitore erros.

Rollback do código só é seguro se o esquema for compatível. Para migração destrutiva, restaure o backup em instância separada, valide e faça a troca controlada; não tente desfazer dados sem um plano revisado. Não execute `docker compose down -v` para atualizar: esse comando destruiria o volume do banco.

## Backup

Política inicial proposta para aprovação da TI: backup completo diário, sete diários, quatro semanais e seis mensais. Meta inicial de RPO: 24 horas; meta de RTO: quatro horas. **Essas metas ainda não foram medidas em restauração real.** Se o negócio exigir RPO menor, habilite arquivamento WAL/PITR com o DBA.

Exemplo para **shell Linux**, com redirecionamento binário seguro:

```sh
umask 077
mkdir -p backups
docker compose exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > backups/reserva.dump
test -s backups/reserva.dump
docker compose exec -T db pg_restore --list < backups/reserva.dump > backups/conteudo.txt
```

Verifique o código de saída de cada comando. Não use redirecionamento de dump binário em versões antigas do Windows PowerShell; use shell Linux ou arquivo interno do container e cópia binária.

Criptografe o dump pelo mecanismo aprovado da empresa e transfira-o para destino separado do servidor, com acesso restrito e monitoramento da cópia. Proteja também configurações, chaves e certificados em cofre/backup criptografado separado. Dumps contêm dados pessoais e histórico de auditoria. Um arquivo existente não comprova que o backup pode ser restaurado.

## Restauração de validação

Use PostgreSQL isolado, sem web/worker corporativos, e destino novo. Os comandos abaixo não apagam nem sobrescrevem o banco de produção; os nomes são exemplos de destino de validação.

```sh
createdb --host=127.0.0.1 --username=operador_restore reserva_restauracao
pg_restore --host=127.0.0.1 --username=operador_restore --dbname=reserva_restauracao --no-owner --no-privileges --exit-on-error backups/reserva.dump
```

Forneça autenticação por mecanismo seguro do PostgreSQL, nunca senha na linha de comando. Para backup criptografado, descriptografe somente em área temporária protegida do ambiente de validação. Registre data, hash do artefato, versão PostgreSQL, duração e resultado.

Com a aplicação apontando **somente para a cópia restaurada**, mantenha `ALLOW_EXTERNAL_SEND=false` e confirme:

- Quatro patrimônios iniciais, especialmente `000004`.
- Usuários, quantidades e status de reservas e empréstimos abertos.
- Auditoria, restrição `no_equipment_overlap` e ausência de conflitos.
- Pendências e leases da outbox.
- Migrações e leitura do calendário.

Faça esse exercício mensalmente. Em recuperação de produção, pare o worker antes da troca de banco e inspecione pendências para evitar avisos antigos. Um backup anterior pode conter mensagens pendentes que já foram enviadas depois da cópia; concilie os registros antes de liberar envio externo. Leases expirados voltam a ser processáveis e lembretes vencidos são descartados.

## Monitoramento e proteção

Monitore saúde do PostgreSQL, espaço em disco, reinícios do worker, pendências antigas, notificações com falha e execução/restauração dos backups. Logs não devem receber formulários de login, Authorization, tokens Slack ou respostas brutas de SMTP/LDAP.

A auditoria não possui edição ou exclusão na aplicação. Isso não a torna imutável contra um DBA: para exigência de evidência resistente a adulteração, defina exportação/coleta externa e política específica. Não foi introduzido um serviço externo fictício para essa finalidade.

Defina com os responsáveis da empresa a retenção de reservas, auditoria, notificações e atributos do AD. Não há expurgo automático de histórico nesta versão. Mudanças futuras nessa política precisam respeitar relações e obrigações aplicáveis.
