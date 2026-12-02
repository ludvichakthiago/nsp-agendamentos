# HNSP no Ubuntu Server 24.04 LTS — HTTP por IP, porta 8082

Instalação direta, sem Docker. Perfil solicitado: `http://IP_DO_SERVIDOR:8082`.

```text
Navegador → Nginx :8082 → Waitress 127.0.0.1:18082 → PostgreSQL local
                                                  ↳ worker systemd
```

O banco usa socket Unix com autenticação `peer`: o usuário Linux `hnsp` acessa o papel PostgreSQL `hnsp`, sem senha de banco em exemplos ou comandos. Não abra 5432 nem 18082 na rede. Caso o PostgreSQL esteja em outra máquina, use credenciais e TLS fornecidos pelo DBA em vez deste perfil local.

**HTTP não criptografa login, senha nem a sessão entre navegador e servidor.** O perfil solicitado usa também LDAP simples na porta 389, sem criptografia até o AD. LDAPS continua disponível por configuração. Este perfil atende ao HTTP escolhido, mas deve ficar restrito à rede interna; para usar credenciais corporativas com proteção de transporte, migre para HTTPS. A aplicação continua usando HTTPS por padrão, e apenas este perfil define `HTTPS_ENABLED=false`.

## 1. Copiar os arquivos

Envie `hnsp-ubuntu24-8082.tar.gz` e o arquivo `.sha256` para `/tmp` no Ubuntu, usando SCP/SFTP ou a ferramenta de sua preferência. O pacote inclui os fontes e a logo, sem `.env` real, SQLite, senhas, certificados privados ou ambiente virtual Windows.

No servidor, confira a soma:

```bash
cd /tmp
sha256sum -c hnsp-ubuntu24-8082.tar.gz.sha256
```

Os comandos seguintes assumem uma **instalação nova e exclusiva** em `/opt/hnsp`. Se esse diretório já contiver uma instalação, siga a seção de atualização antes de extrair sobre ela.

## 2. Pacotes e usuário de serviço

Execute com uma conta que tenha `sudo`. Se Nginx ou PostgreSQL já estiverem instalados, os comandos de pacotes preservam a instalação existente; não substitua configurações de outros sites.

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx postgresql postgresql-contrib
sudo mkdir -p /opt
sudo tar -xzf /tmp/hnsp-ubuntu24-8082.tar.gz -C /opt
sudo useradd --system --home-dir /opt/hnsp --no-create-home --shell /usr/sbin/nologin hnsp
sudo install -d -o root -g hnsp -m 0750 /etc/hnsp
sudo python3 -m venv /opt/hnsp/.venv
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo systemctl enable --now postgresql
```

Se o usuário `hnsp` já existir, confira sua finalidade e pule `useradd`; não reutilize uma conta de outra aplicação. O código e o ambiente virtual ficam sob propriedade de root, com leitura/execução para a conta de serviço. A aplicação não precisa modificar o próprio código.

## 3. PostgreSQL

Para um banco novo:

```bash
sudo -u postgres createuser --no-superuser --no-createdb --no-createrole hnsp
sudo -u postgres createdb --owner=hnsp hnsp
sudo -u postgres psql -d hnsp -v ON_ERROR_STOP=1 -c 'CREATE EXTENSION IF NOT EXISTS btree_gist;'
sudo -u hnsp psql -d hnsp -v ON_ERROR_STOP=1 -c 'SELECT current_user, current_database();'
```

O último comando precisa retornar usuário `hnsp` e banco `hnsp`. Se falhar por autenticação, peça ao DBA que confirme a regra local `peer` do `pg_hba.conf`; não configure `trust` nem libere acesso público. Se o papel ou banco já existir, confirme que pertence a esta aplicação antes de pular os comandos de criação.

## 4. Configuração do endereço e do AD

Substitua `IP_DO_SERVIDOR` pelo IPv4 real. O gerador cria uma chave aleatória diretamente no arquivo protegido e não a imprime. Ele recusa sobrescrever uma configuração existente.

```bash
sudo /opt/hnsp/.venv/bin/python /opt/hnsp/scripts/configure_ubuntu.py --ip IP_DO_SERVIDOR
sudo chown root:hnsp /etc/hnsp/hnsp.env
sudo chmod 0640 /etc/hnsp/hnsp.env
sudoedit /etc/hnsp/hnsp.env
```

Preencha no próprio servidor:

- `LDAP_HOST`: IP do AD ou nome do controlador, sem esquema de URL.
- `LDAP_SCHEME=ldap` e `LDAP_PORT=389`: perfil solicitado sem TLS. Para LDAPS, use `ldaps` e porta 636.
- `LDAP_DOMAIN`: domínio UPN.
- `LDAP_BASE_DN`: Base DN.
- `LDAP_ADMIN_GROUP_DN`: DN exato do grupo administrativo.
- `LDAP_BIND_DN` e `LDAP_BIND_PASSWORD`: conta de consulta somente leitura.
- `LDAP_CA_FILE`: caminho PEM da CA corporativa, se não estiver no trust store do sistema.

No modo `ldap`, `LDAP_CA_FILE` pode ficar vazio. Se optar por `ldaps` com CA privada, coloque a cadeia pública em `/etc/hnsp/ad-ca.pem`, com leitura para o grupo `hnsp`, e configure esse caminho. A validação do certificado continua obrigatória apenas nesse modo.

Os campos `ALLOWED_HOSTS`, `APP_URL` e `CSRF_TRUSTED_ORIGINS` serão preenchidos pelo gerador. O host não leva porta em `ALLOWED_HOSTS`; os dois URLs levam `http://` e `:8082`.

Este arquivo é lido por `python-dotenv`, não deve ser executado com `source`. Para valores com espaços ou caracteres especiais, use aspas conforme o formato `.env`. Não envie seu conteúdo ao chat. SMTP, Slack e envios reais permanecem desabilitados.

**O perfil de produção exige AD configurado e não ativa demonstração automaticamente.** Sem esses dados, os serviços não iniciam; isso é intencional. Não execute `scripts/start_demo.py` no servidor para contornar essa validação: ele é destinado à demonstração local com SQLite.

## 5. Migrações e arquivos estáticos

Depois de preencher a configuração:

```bash
cd /opt/hnsp
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py migrate --noinput
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py collectstatic --noinput
```

`collectstatic` é executado pela conta de implantação, pois grava no diretório do código. As migrações criam o esquema, a restrição contra sobreposição e os quatro equipamentos. Não copie o arquivo `demo.sqlite3` para o servidor; reservas demonstrativas não são migradas.

## 6. Serviços e Nginx na porta 8082

Confira antes se a porta está livre:

```bash
sudo ss -ltnp 'sport = :8082'
```

Se houver outro serviço usando essa porta, resolva a atribuição antes de prosseguir; não encerre processos de outro sistema. Depois:

```bash
sudo install -m 0644 /opt/hnsp/deploy/ubuntu24/hnsp-web.service /etc/systemd/system/hnsp-web.service
sudo install -m 0644 /opt/hnsp/deploy/ubuntu24/hnsp-worker.service /etc/systemd/system/hnsp-worker.service
sudo install -m 0644 /opt/hnsp/deploy/ubuntu24/hnsp.nginx.conf /etc/nginx/sites-available/hnsp
sudo ln -s /etc/nginx/sites-available/hnsp /etc/nginx/sites-enabled/hnsp
sudo nginx -t
sudo systemctl daemon-reload
sudo systemctl enable --now hnsp-web hnsp-worker
sudo systemctl enable --now nginx
sudo systemctl reload nginx
```

Não exclua o site padrão nem configurações existentes do Nginx. Se o link de HNSP já existir, inspecione-o e pule `ln -s`. O proxy preserva o cabeçalho Host **incluindo a porta 8082**, necessário para os formulários protegidos por CSRF.

Se usar UFW, libere 8082 apenas para a sub-rede interna autorizada, substituindo `SUA_REDE_INTERNA/CIDR`:

```bash
sudo ufw allow from SUA_REDE_INTERNA/CIDR to any port 8082 proto tcp
```

Não ative ou redefina o firewall sem conferir o acesso SSH e a política existente.

## 7. Conferência

```bash
sudo systemctl status hnsp-web hnsp-worker --no-pager
sudo journalctl -u hnsp-web -u hnsp-worker -n 50 --no-pager
curl -I http://IP_DO_SERVIDOR:8082/entrar/
```

Para verificar diretamente o backend, preserve o Host real (loopback não está em `ALLOWED_HOSTS`):

```bash
curl -I -H 'Host: IP_DO_SERVIDOR:8082' http://127.0.0.1:18082/entrar/
```

Acesse **`http://IP_DO_SERVIDOR:8082`** no navegador. Verifique logo, modo escuro, login AD, usuário comum sem painel TI, administrador pelo grupo real, criação/cancelamento e conflitos no calendário. Confirme o local real de retirada no catálogo.

`manage.py check --deploy` emitirá avisos de HTTPS/HSTS/cookies seguros neste perfil HTTP: eles são esperados e não são silenciados. Use-os para planejar a passagem a HTTPS; a aplicação continua com `DEBUG=false`, PostgreSQL e LDAP obrigatório.

## Diagnóstico rápido

| Sintoma | Verificação |
|---|---|
| Erro 502 | `systemctl status hnsp-web` e `journalctl`; AD incompleto impede iniciar |
| Host inválido / 400 | IP real em `ALLOWED_HOSTS`, sem porta |
| CSRF / 403 ao enviar formulário | Origem `http://IP:8082`, proxy preservando `$http_host`, cookies atualizados |
| Redireciona para HTTPS | `HTTPS_ENABLED=false` no arquivo efetivamente usado; reinicie web |
| Erro PostgreSQL peer | Conta Linux `hnsp`, papel PostgreSQL `hnsp`, regra local e socket corretos |
| Visual antigo | `collectstatic`, reiniciar web e Ctrl+F5 no navegador |
| Sem notificações reais | Canais e `ALLOW_EXTERNAL_SEND` estão desligados por padrão |

## Atualização e backup

Antes de atualizar, faça backup do PostgreSQL e guarde o pacote anterior. A configuração externa fica preservada em `/etc/hnsp/hnsp.env`. Pare web e worker durante alterações incompatíveis, atualize o código/dependências, aplique migrações e `collectstatic`, e só então reinicie ambos. Não execute novamente o gerador sobre um ambiente já configurado.

Backup local, em Bash no Ubuntu:

```bash
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp
sudo -u hnsp pg_dump --dbname=hnsp --format=custom --file=/var/backups/hnsp/hnsp-$(date +%Y%m%d-%H%M%S).dump
```

Copie os backups para destino separado e protegido. `/etc/hnsp/hnsp.env` contém segredos e precisa de backup criptografado separado. Política de retenção e teste de restauração estão em `docs/OPERACAO.md`; adapte os nomes do banco ao perfil `hnsp`.

Para habilitar HTTPS futuramente, instale certificado confiável, ajuste o servidor Nginx para SSL (inclusive se mantiver porta 8082), mude os URLs para `https://`, defina `HTTPS_ENABLED=true` e reinicie a aplicação.

## Limite da validação desta entrega

Arquivos preparados e testes Python executados no ambiente de desenvolvimento Windows. Nginx e systemd precisam ser validados no Ubuntu com `nginx -t`, status dos serviços e acesso real ao endereço. Não foi realizada conexão SSH ao seu servidor nem validação corporativa do AD/SMTP/Slack.

Referências: [PostgreSQL no Ubuntu](https://ubuntu.com/server/docs/install-and-configure-postgresql/), [proxy HTTP Nginx](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [execução de serviços systemd](https://www.freedesktop.org/software/systemd/man/systemd.exec.html).
