# Recorte de imagens, banner, cartão da equipe e digitação no chat

Requer a atualização do chat já instalada, com migração **0007**. Este pacote aplica a **0008**, publica novos estáticos e altera o limite de upload do Nginx. Nenhuma nova dependência ou integração externa foi adicionada.

## O que muda

- Foto: ao selecionar JPEG, PNG ou WebP de até **20 MB** e **40 milhões de pixels**, abre um diálogo de recorte quadrado. Arraste a imagem, use zoom ou as setas e confirme **Usar recorte**. Só o JPEG reduzido é enviado ao clicar **Salvar perfil**; o arquivo original permanece no navegador.
- Banner: o cabeçalho do perfil fica maior, com recorte horizontal **3:1**. Foto e banner podem ser trocados ou removidos separadamente. Dados corporativos continuam somente para leitura.
- O navegador reduz a foto para 512×512 e o banner para 1200×400. O servidor valida o conteúdo, limita cada arquivo recebido a 800 KB e converte novamente para JPEG sem metadados; a foto armazenada fica em 256×256. Os dois ficam no banco e no backup PostgreSQL. Não há pasta pública de uploads.
- Se houver erro de envio, o formulário preserva as escolhas e mostra orientação, inclusive para HTTP 413. Sem JavaScript, o recorte não existe e continuam valendo os limites dos arquivos recebidos pelo servidor.
- Na lista da TI, passar o mouse, focar pelo teclado ou tocar abre o cartão ampliado: banner, foto, nome de exibição, login, departamento e e-mail. Dados ausentes aparecem como **Não informado**. Somente a TI acessa esses dados e as imagens. Escape, botão de fechar ou clique fora dispensam o cartão.
- Chat: informa **nome está digitando…** para os outros participantes. Envia somente estado temporário, nunca o conteúdo do rascunho. Atualiza em aproximadamente dois segundos com a conversa aberta; o sinal expira em seis segundos sem renovação. Fecha/para ao enviar, tirar o foco, ocultar a página ou encerrar a sessão. Múltiplas abas/sessões são independentes e o nome aparece uma única vez.
- O limite do proxy passa de 1 MB para **5 MB por requisição**, suficiente para as duas imagens já reduzidas. Não use limite ilimitado. A proporção 4:3 não era uma restrição de upload: o HTTP 413 é uma recusa pelo tamanho do corpo. [Referência oficial do Nginx](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size).

## Transferir — PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-perfil-banner-digitacao-update.tar.gz" "PROJECT_DIR\dist\hnsp-perfil-banner-digitacao-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Instalar — PuTTY

```bash
cd /tmp
sha256sum -c hnsp-perfil-banner-digitacao-update.tar.gz.sha256
```

Após `OK`, um comando por vez; pare em caso de erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-banner-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-banner-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp config/urls.py core templates static
sudo cp -a /etc/nginx/sites-available/hnsp /var/backups/hnsp-fontes/nginx-antes-banner-$(date +%Y%m%d-%H%M%S).conf
sudo tar -xzf /tmp/hnsp-perfil-banner-digitacao-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo nano /etc/nginx/sites-available/hnsp
```

No arquivo do site, troque a linha existente:

```nginx
client_max_body_size 1m;
```

por:

```nginx
client_max_body_size 5m;
```

Mantenha essa diretiva dentro do `server` que atende a porta 8082. Preserve as demais configurações. Se seu arquivo ativo tiver outro caminho, use esse caminho tanto no backup quanto na edição. O arquivo entregue em `/opt/hnsp/deploy/ubuntu24/hnsp.nginx.conf` já tem o novo limite para novas instalações, mas não é copiado sobre o arquivo ativo automaticamente.

Salve com Ctrl+O, Enter, Ctrl+X. Então:

```bash
sudo nginx -t
```

Somente se o teste do Nginx passar:

```bash
sudo systemctl reload nginx
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl status hnsp-web hnsp-worker --no-pager
```

## Validar

Todos devem usar Ctrl+F5. Selecione uma imagem horizontal grande, ajuste o recorte e salve. Repita para o banner. Confira remoção, salvamento das duas imagens, modo claro/escuro e o cartão da equipe. Use duas contas autorizadas para testar digitação e aguarde a expiração após parar. Colaboradores continuam sem acesso ao perfil, imagens da equipe e chat.

O recorte e o salvamento foram conferidos em demonstração local com imagens fictícias. O Nginx está no Ubuntu e precisa ser validado pelos comandos acima; o servidor corporativo não foi acessado durante o desenvolvimento.

## Recuperação

Pare os serviços, restaure o backup de fontes e a configuração do Nginx, publique estáticos, execute `nginx -t`, recarregue o Nginx e reinicie os serviços. O campo opcional de banner e a tabela temporária de digitação podem permanecer no banco para preservar os banners durante um recuo do código. Reverter a migração 0008 exclui banners e registros de digitação; não faça isso apenas para recuar a interface. Guarde o backup PostgreSQL e considere alterações posteriores antes de restaurar o banco inteiro.
