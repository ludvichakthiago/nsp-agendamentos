# Atualizar a instalação existente para LDAP simples na porta 389

Esta atualização foi solicitada para permitir conexão sem certificado ao AD. LDAPS permanece como opção; não há fallback automático de transporte. LDAP simples transmite as credenciais sem criptografia no trecho até o AD.

O pacote `hnsp-ldap-389-update.tar.gz` contém somente `config/settings.py`, `core/directory.py` e este guia, sob a pasta `hnsp/`. Não contém banco nem `.env`. Nenhuma migração de banco ou nova dependência é necessária.

## 1. Transferir e conferir

Transfira o pacote e seu arquivo `.sha256` do Windows para `/tmp` do Ubuntu, usando SCP ou WinSCP. No PuTTY:

```bash
cd /tmp
sha256sum -c hnsp-ldap-389-update.tar.gz.sha256
```

Prossiga somente se aparecer `OK`.

## 2. Aplicar sobre /opt/hnsp

Se web e worker já estiverem instalados e ativos, pare ambos antes de substituir os fontes:

```bash
sudo systemctl stop hnsp-web hnsp-worker
```

Se ainda não instalou esses serviços, pule esse comando. Preserve uma cópia dos dois arquivos que serão alterados:

```bash
sudo cp -n /opt/hnsp/config/settings.py /opt/hnsp/config/settings.py.pre-ldap389
sudo cp -n /opt/hnsp/core/directory.py /opt/hnsp/core/directory.py.pre-ldap389
sudo tar -xzf /tmp/hnsp-ldap-389-update.tar.gz -C /opt
```

O arquivo externo `/etc/hnsp/hnsp.env`, a chave da aplicação, o ambiente virtual e o PostgreSQL ficam preservados. Não execute novamente o gerador de configuração.

## 3. Ajustar o arquivo existente

```bash
sudo nano /etc/hnsp/hnsp.env
```

Adicione a variável de transporte e altere a porta antiga:

```dotenv
LDAP_SCHEME=ldap
LDAP_PORT=389
```

`LDAP_HOST` passa a aceitar diretamente o IP do controlador. Mantenha o domínio e Base DN corretos. `LDAP_CA_FILE` pode ficar vazio neste modo. Não duplique variáveis: edite a ocorrência existente, quando houver.

Os campos `LDAP_ADMIN_GROUP_DN`, `LDAP_BIND_DN` e `LDAP_BIND_PASSWORD` continuam obrigatórios em produção. O perfil administrativo ainda depende do DN real do grupo consultado no AD, nunca de uma escolha do usuário. Preencha senhas apenas no servidor e não envie o arquivo completo ao chat.

Salve com Ctrl+O, Enter e Ctrl+X.

## 4. Validar e continuar

Depois de completar os campos obrigatórios:

```bash
cd /opt/hnsp
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py check
```

Esse comando valida a configuração da aplicação, mas não prova que o AD aceitou o login. Se os serviços já estiverem instalados, reinicie:

```bash
sudo systemctl restart hnsp-web hnsp-worker
```

Se ainda está na instalação inicial, retome o guia `deploy/ubuntu24/LEIA-ME.md` a partir das migrações e arquivos estáticos, seguido da instalação dos serviços/Nginx. Só considere o AD integrado após validar contas e grupos reais. Se o controlador exigir LDAP signing ou outro método que recuse simple bind, será necessário ajustar o transporte/autenticação com o responsável pelo AD, sem alterar políticas do domínio automaticamente.

## Voltar para LDAPS futuramente

Configure `LDAP_SCHEME=ldaps`, `LDAP_PORT=636`, hostname compatível com o certificado e CA confiável. Reinicie web e worker. O modo LDAPS continua validando certificados; uma falha não muda para LDAP simples.
