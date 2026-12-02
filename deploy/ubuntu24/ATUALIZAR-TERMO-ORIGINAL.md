# Atualizar para o termo original aprovado

Esta atualização usa o PDF convertido do ODT original como base, acrescentando somente o preenchimento. Preserva cabeçalho, rodapé, texto, linhas e assinaturas. Os X de Mouse e Outro ficam centralizados nos parênteses, conforme a prévia aprovada. Não altera a fila CUPS já configurada nem envia impressão durante a instalação.

## 1. Windows — PowerShell

```powershell
scp "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz" "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## 2. Servidor — PuTTY

Execute um comando por vez e pare se houver erro. Não coloque barras invertidas no final. O checksum precisa retornar OK antes de continuar.

```bash
cd /tmp
sha256sum -c hnsp-ubuntu24-8082.tar.gz.sha256
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o postgres -g postgres -m 0700 /dados/hnsp/backups
sudo -u postgres pg_dump -h /var/run/postgresql -p 5433 -Fc -f /dados/hnsp/backups/antes-termo-original-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /dados/hnsp/backups/fontes
sudo tar -czf /dados/hnsp/backups/fontes/antes-termo-original-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-ubuntu24-8082.tar.gz --strip-components=1 -C /opt/hnsp
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check_printer
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl is-active hnsp-web hnsp-worker
```

Mantenha /etc/hnsp/hnsp.env, PRINT_ENABLED=true, PRINT_QUEUE=informatica e PRINT_LP_PATH=/usr/bin/lp como já configurados. Não recadastre a impressora. O pacote não contém a configuração real do servidor e não troca esse arquivo. Não precisa instalar LibreOffice no servidor: o PDF base já acompanha os fontes.

## 3. Conferir

Use Ctrl+F5 no site. Em uma nova retirada, escolha Registrar sem imprimir e abra o PDF nos detalhes para conferir o padrão aprovado. Depois, se quiser enviar o documento físico, use Enviar à impressora nos detalhes, informe a justificativa e confirme. Essa ação gera impressão real; a atualização em si não gera uma nova solicitação de impressão.

Os termos já gerados continuam com os PDFs armazenados na retirada, inclusive os que usavam o layout anterior. A atualização não altera silenciosamente documentos históricos nem tenta imprimi-los novamente. Pendências de impressão já existentes continuam no banco e podem ser processadas quando o worker reiniciar. Para corrigir um termo antigo, é necessário um fluxo explícito de nova versão, preservando o PDF anterior; não edite o banco nem substitua arquivos manualmente.

O formulário padrão tem espaços fixos. Se um texto não couber mesmo reduzindo o preenchimento até 8 pt, o registro mostra uma validação; não corta o conteúdo nem move elementos do documento. Matrícula e assinaturas permanecem em branco.

## Recuar

Pare hnsp-web e hnsp-worker, restaure requirements.txt/config/core/templates/static do backup de fontes, execute collectstatic novamente e reinicie os serviços. Não restaure o banco inteiro por cima de reservas novas; esta mudança de renderização não requer reverter migrações. Preserve os backups e os PDFs históricos.
