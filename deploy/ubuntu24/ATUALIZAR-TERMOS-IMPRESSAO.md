# Termo de empréstimo e impressão na retirada

## O que muda

- Ramal obrigatório nas novas reservas e na edição; reservas antigas mantêm o valor vazio até serem editadas. Matrícula fica em branco no termo.
- Na confirmação de retirada, um diálogo oferece registrar e imprimir, registrar sem imprimir ou voltar. O movimento respeita a preferência de movimento reduzido. Sem JavaScript há uma seleção de impressão no formulário.
- O responsável pelo empréstimo é o nome completo corporativo da TI que efetivamente confirmou a retirada. O colaborador é o responsável da reserva, inclusive reservas feitas em nome de outra pessoa. Apelidos do perfil não entram no termo.
- O termo usa a data real de retirada e a devolução prevista. Mouse é marcado quando selecionado; HDMI e acessórios descritos entram em Outro. Carregador e teclado não são marcados automaticamente. Matrícula, assinaturas, carimbos e datas das assinaturas ficam em branco.
- O FOR-DEMO-01 v01 agora utiliza o PDF convertido do ODT original como fundo imutável. O preenchimento apenas acrescenta texto nos espaços existentes: não redesenha cabeçalho, textos, fontes originais, logotipos, linhas ou assinaturas. As datas são preenchidas no formato do padrão (dia, mês e ano, sem acrescentar campo de horário).
- O PDF e os dados daquele momento ficam no PostgreSQL, vinculados ao movimento. Edições posteriores não modificam o termo. Registros de retirada anteriores à atualização não ganham termos retroativos com nomes ou datas presumidos.
- O termo fica disponível nos detalhes da reserva somente para a TI. O acesso direto e o envio manual também exigem TI e sessão válida.

## Windows: copiar pacote

```powershell
scp "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz" "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Servidor: atualizar fontes e banco

Execute um comando de cada vez; pare se ocorrer erro. Primeiro confirme OK no checksum.

```bash
cd /tmp
sha256sum -c hnsp-ubuntu24-8082.tar.gz.sha256
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o postgres -g postgres -m 0700 /dados/hnsp/backups
sudo -u postgres pg_dump -h /var/run/postgresql -p 5433 -Fc -f /dados/hnsp/backups/antes-termos-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /dados/hnsp/backups/fontes
sudo tar -czf /dados/hnsp/backups/fontes/antes-termos-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-ubuntu24-8082.tar.gz --strip-components=1 -C /opt/hnsp
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
```

Preserve /etc/hnsp/hnsp.env. Adicione somente estas linhas, inicialmente com impressão desligada:

```dotenv
PRINT_ENABLED=false
PRINT_QUEUE=informatica
PRINT_LP_PATH=/usr/bin/lp
```

```bash
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl is-active hnsp-web hnsp-worker
```

Ctrl+F5 no navegador. Já é possível preencher ramal, registrar sem impressão e abrir o PDF. Esta atualização instala as migrações 0010 (se ainda não aplicada) e 0011. Não troca configuração do AD, banco, SMTP, Slack ou Nginx.

## Configurar a impressora no Ubuntu

A aplicação envia o PDF para a fila CUPS chamada `informatica`; não usa a impressora padrão do navegador. A fila escolhe o protocolo/driver e conversa com o equipamento. Não há instalação automática nem escolha silenciosa entre os dois endereços fornecidos.

Modelo informado: Samsung 4020 (família ProXpress M4020). A ficha oficial da SL-M4020ND lista PostScript 3 e PDF 1.7, mas ainda precisamos consultar a unidade para confirmar o protocolo ativo e o caminho IPP. Referência: https://support.hp.com/us-en/product/product-specs/samsung-proxpress-sl-m4020-laser-printer-series/model/16463036

Endereços informados: compartilhamento `\\192.0.2.9\informatica` e IP direto `198.51.100.38`. Vamos consultar primeiro o IP direto. O compartilhamento Windows não é um servidor CUPS. Não crie uma segunda fila nem altere uma fila existente sem conferir `lpstat -v informatica`.

Diagnóstico no servidor 40, sem enviar documento:

```bash
sudo apt install -y cups cups-client cups-ipp-utils netcat-openbsd
sudo systemctl enable --now cups
nc -zv -w 3 198.51.100.38 631
nc -zv -w 3 198.51.100.38 9100
timeout 15 ipptool -tv ipp://198.51.100.38/ipp/print /usr/share/cups/ipptool/get-printer-attributes.test
```

Falha em uma dessas consultas não significa que a impressora não funcione: o serviço pode estar desativado, o caminho IPP pode ser diferente ou uma ACL pode bloquear a sub-rede. Use o resultado para escolher IPP Everywhere ou uma fila com driver PostScript, sem presumir integração validada. Não envie PDF diretamente à porta 9100 durante o diagnóstico.

Preparação, sem impressão:

```bash
sudo apt update
sudo apt install -y cups cups-client cups-ipp-utils
sudo systemctl enable --now cups
lpstat -p
```

Se o equipamento suportar IPP, a consulta a seguir apenas lê capacidades; não imprime. O caminho `/ipp/print` é comum, mas depende do modelo:

```bash
ipptool -tv ipp://198.51.100.38/ipp/print /usr/share/cups/ipptool/get-printer-attributes.test
```

### Resultado validado da consulta da Samsung no hospital

A consulta enviada pela TI retornou successful-ok em `ipp://198.51.100.38:631/ipp/print`, estado idle e aceitação de trabalhos. O campo `document-format-supported` inclui `application/postscript` e `image/urf`, mas não `application/pdf`; `pdf-versions-supported` retornou none. Portanto não use fila raw para enviar o PDF, nem presuma IPP Everywhere apenas porque a consulta passou. Usaremos conversão no CUPS para PostScript com driver adequado.

Instale os filtros e identifique o modelo de driver realmente disponível:

```bash
sudo apt install -y cups-filters ghostscript
lpinfo -m | grep -Ei 'generic.*postscript|samsung.*(332|382|402)'
lpstat -v informatica
```

Se a fila ainda não existir, `lpstat -v informatica` pode retornar “Unknown destination”; isso é esperado nessa etapa. Envie a saída de `lpinfo -m` para escolher o identificador exato. Não substitua o modelo por raw. A fila existente, se houver, deve ser examinada antes de qualquer mudança.

Depois de selecionar o identificador real do driver PostScript, o formato do cadastro é:

```text
sudo lpadmin -p informatica -E -v ipp://198.51.100.38:631/ipp/print -m IDENTIFICADOR_EXATO_DO_DRIVER
sudo lpadmin -p informatica -o printer-is-shared=false -o job-sheets-default=none,none
sudo lpadmin -p informatica -o media-default=iso_a4_210x297mm -o sides-default=one-sided
```

O bloco acima é um modelo, não deve ser copiado com o placeholder. CUPS recebe o PDF da aplicação e o converte para PostScript antes de transmiti-lo. Não é necessário usar o compartilhamento Windows em 192.0.2.9 para este caminho.

Depois de criar a fila correta, valide como o usuário da aplicação, sem enviar papel:

```bash
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check_printer
```

Esse teste confirma apenas que a fila existe e pode ser consultada. Não confirma driver, conectividade física ou papel. O primeiro teste físico deve ser feito pela TI com autorização, confirmando uma retirada e escolhendo imprimir depois da habilitação abaixo.

## Habilitar envio

Somente após configurar a fila, altere em /etc/hnsp/hnsp.env:

```dotenv
PRINT_ENABLED=true
```

```bash
sudo systemctl restart hnsp-web hnsp-worker
```

O canal de impressão é separado de `ALLOW_EXTERNAL_SEND`, usado para SMTP/Slack. Não altere essas flags para habilitar impressão. No modo demo nunca há envio físico, mesmo se PRINT_ENABLED for true.

## Operação e falhas

- A retirada, o termo e a solicitação de impressão são gravados na mesma transação. Nenhum PDF é enviado antes da confirmação no banco. A geração do PDF com falha não registra uma retirada incompleta.
- O worker existente `hnsp-worker` processa também a impressão, geralmente em até cinco segundos quando ocioso. A fila e o PDF ficam no banco e sobrevivem a reinícios; não há arquivo temporário solto com o termo no servidor.
- A aceitação pelo CUPS aparece como “Aceito pela fila de impressão”, com identificador. Isso não é confirmação de papel impresso. Uma impressora offline pode manter o trabalho na fila CUPS.
- Timeout, resposta não confirmada ou reinício durante o envio deixam estado “Envio não confirmado”. Não há reenvio automático nesses casos porque o primeiro envio pode já ter sido aceito.
- Confira CUPS/impressora antes de usar “Enviar à impressora” nos detalhes. O reenvio de falhas exige confirmação e justificativa, registradas na auditoria. Envios pendentes ou aceitos não podem ser duplicados pelo botão.
- Consultas administrativas úteis: `lpstat -W not-completed -o informatica`, `lpstat -p informatica` e `journalctl -u cups --since today`. Evite compartilhar logs brutos que contenham dados pessoais.
- O backup PostgreSQL existente inclui os PDFs e as solicitações. Os arquivos `core/assets/loan-template-example.pdf` (formulário fictício) fornece apenas um modelo demonstrativo e deve acompanhar os fontes. ODT não é editado nem convertido no servidor; a geração usa o PDF base e pypdf. PDFs de retiradas anteriores permanecem como foram originalmente armazenados; esta correção não os substitui silenciosamente.

## Validação e limites

Desenvolvimento usa dados fictícios e mocks de `lp`; nenhuma página de teste real é enviada. O PDF de exemplo foi renderizado e comparado com o modelo original; não houve diferenças visuais fora dos espaços de preenchimento. Textos que não caibam no campo, mesmo com redução até 8 pt, são recusados com mensagem de validação; nenhum conteúdo é cortado nem o padrão é deslocado para outra página. A impressão física só será considerada integrada depois da validação na impressora do hospital.

Teste com conta TI: criar reserva com ramal e acessórios; confirmar retirada sem impressão; abrir PDF; conferir nome corporativo de ambos, patrimônio com zeros, datas e campos em branco. Após configurar a fila, testar a opção com impressão. Conta comum não pode abrir as rotas de termo ou enviar impressão.

Para recuar, pare os serviços, restaure os fontes do backup, reinstale os requisitos antigos se necessário, colete estáticos e reinicie. As tabelas e colunas novas podem permanecer sem reverter a migração; não apague termos ou restaure todo o banco por cima de novas reservas. Não remova backups.

Referências: [CUPS: impressão por linha de comando](https://www.cups.org/doc/options.html) e [administração de filas](https://www.cups.org/doc/admin.html).
