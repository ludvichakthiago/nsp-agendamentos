# HNSP — agendamento interno de equipamentos

Aplicação Django em português brasileiro para reservar equipamentos e registrar sua retirada e devolução física. Implementada em `PROJECT_DIR`, como projeto independente.

**Situação:** exemplo com adaptadores configuráveis de AD, SMTP e Slack. Os testes usam contas fictícias e mocks; a demonstração bloqueia envios externos.

## Executar a demonstração no Windows

Pré-requisito para instalação em outra máquina: Python 3.12+ com pip. Neste ambiente já existe `.venv` com as dependências instaladas.

```powershell
cd PROJECT_DIR
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts\start_demo.py
```

Abra <http://127.0.0.1:8000>. A tela oferece duas contas **fictícias**: usuário e TI. Não há senha demonstrativa. O inicializador Python prepara banco e estáticos e inicia Waitress, configura explicitamente `AUTH_MODE=demo`, usa SQLite e força `ALLOW_EXTERNAL_SEND=false`. Ele não modifica o arquivo `.env` nem a política de execução do PowerShell. Para encerrar, pressione Ctrl+C. Alterações no código exigem reiniciar o servidor.

Se a porta estiver ocupada, use `scripts\start_demo.py --port 8010` no mesmo comando. O arquivo `start-demo.ps1` é uma alternativa para ambientes que já permitem scripts PowerShell; não é necessário habilitar sua execução.

Se o ambiente bloquear o acesso ao servidor de desenvolvimento, use Waitress no mesmo terminal, após preparar a demonstração:

```powershell
$env:APP_ENV='development'
$env:AUTH_MODE='demo'
$env:DATABASE_ENGINE='sqlite'
$env:EMAIL_ENABLED='true'
$env:SLACK_ENABLED='true'
$env:ALLOW_EXTERNAL_SEND='false'
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py demo
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8010 config.wsgi:application
```

Nesta execução, use <http://127.0.0.1:8010>. Pare o servidor com Ctrl+C. As reservas demonstrativas ficam em `demo.sqlite3`, ignorado pelo Git. Nunca reutilize esse banco em produção.

## Identidade HNSP e fluxo do usuário

A navegação dos painéis usa somente o símbolo transparente fornecido, em `static/images/brand-symbol.svg`. A tela de entrada usa a logo completa, em `static/images/brand-dark.svg`, e a paleta HNSP definida em `static/hnsp.css`. Os ajustes de apresentação estão em `static/hnsp.css`. O painel começa pelo catálogo, com acesso direto a **Reservar** e **Agenda**; o formulário mantém somente os dados essenciais visíveis e um resumo antes da confirmação. Observações são opcionais.

Com antecedência mínima zero, a reserva aceita o **minuto atual** para retirada imediata. Minutos anteriores são recusados; a devolução deve estar no futuro. Se a TI configurar antecedência maior que zero, ela continua obrigatória.

O botão **Modo escuro / Modo claro**, no topo das telas, alterna a aparência e mantém a preferência neste navegador, inclusive após recarregar a página. A preferência é local e não altera a conta corporativa.

Após atualizar o código, encerre a demonstração com Ctrl+C e execute novamente o inicializador Python: ele atualiza também os arquivos estáticos.

## Funcionalidades implementadas

- Cadastro inicial dos notebooks Lenovo `1001`, Dell `1002`, Vaio `1003` e projetor Epson **`000004`**, mantendo patrimônio como texto.
- Catálogo, calendário semanal por padrão com botões de mês/dia e filtro, criação em dois passos, consultas pessoais e histórico.
- Confirmação imediata, edição e cancelamento com controle de versão e autorização por objeto.
- Painel de TI, pesquisa e filtros, reservas em nome de usuários já conhecidos, cadastro/edição/desativação de equipamentos.
- Manutenção por período, liberação justificada, registro explícito de retirada/devolução, condições, não retirada e atraso. Retirada antecipada pela TI com justificativa ajusta o início automaticamente e revalida conflitos.
- Prorrogação administrativa de empréstimo em uso, com justificativa e revalidação de conflitos. A retirada prevista permanece preservada nesse caso.
- Autenticação LDAP ou LDAPS configurável, grupo administrativo por DN, grupos aninhados opcionais, sessões e revalidação de privilégios.
- Outbox transacional, lembrete uma hora antes da devolução prevista (configurável), retries limitados, recuperação de leases após reinício e painel de falhas.
- Auditoria de operações, razões e campos alterados. Sem exclusão de equipamentos pela interface.
- Interface responsiva, foco visível, controles de teclado, confirmação de operações e mensagens de correção.

O local de retirada inicial é **“Consultar a equipe de TI”**: o local real não foi fornecido e deve ser cadastrado pela TI.

## Arquitetura e organização

Monólito Django + PostgreSQL, com processo web e worker separado. A fila fica no próprio banco, dispensando Redis. Templates e JavaScript local evitam um segundo projeto frontend e dependências de CDN. Waitress atende a aplicação e WhiteNoise serve os arquivos estáticos; Nginx encerra HTTPS na proposta de implantação interna.

```text
config/                  configuração, rotas e entrada WSGI
core/models.py           entidades e integridade relacional
core/services.py         transações e regras de equipamentos/reservas/manutenção
core/directory.py        consultas e binds LDAP/LDAPS
core/authentication.py   backend de autenticação e revalidação de privilégios
core/notifications.py    outbox, leases e adaptadores SMTP/Slack
core/forms.py            validação dos formulários
core/views.py            autorização HTTP, consultas e apresentação
core/migrations/         esquema, dados iniciais e restrição PostgreSQL
templates/ + static/     interface, calendário e estilos sem CDN
tests/                   testes de domínio, permissões, integrações e concorrência
deploy/                  proxy HTTPS e diretório da CA corporativa
docs/                    arquitetura, configuração, operação e evidências
```

Documentação detalhada: [arquitetura e regras](docs/ARQUITETURA.md), [AD e canais](docs/INTEGRACOES.md), [implantação e backup](docs/OPERACAO.md), [validação e pendências](docs/VALIDACAO.md).

Para o servidor solicitado (**Ubuntu Server 24.04 LTS, PostgreSQL, Nginx e HTTP por IP na porta 8082**), siga [o guia específico](deploy/ubuntu24/LEIA-ME.md). Ele inclui serviços systemd, configuração Nginx, geração de ambiente protegido e instalação sem Docker. Gere o pacote com `python scripts/package_release.py`; ele exclui bancos demonstrativos e configurações reais.

## Configuração

O transporte do AD é explícito: `LDAP_SCHEME=ldap` com `LDAP_PORT=389` permite LDAP simples sem certificado; `LDAP_SCHEME=ldaps` com porta 636 valida o certificado. O padrão geral é LDAPS, e o perfil Ubuntu solicitado usa LDAP simples. Não há fallback automático. LDAP simples não criptografa credenciais até o AD.

Copie `.env.example` para `.env` e preencha **apenas o arquivo local**, fora do repositório. `.env.demo.example` contém uma alternativa explicitamente demonstrativa. Variáveis do processo prevalecem sobre `.env`.

Produção exige `APP_ENV=production`, `AUTH_MODE=ldap`, `DATABASE_ENGINE=postgresql`, chave de sessão com pelo menos 50 caracteres aleatórios, `ALLOWED_HOSTS` explícito e configuração LDAP completa. O processo recusa iniciar com modo demo ou SQLite em produção.

Os canais precisam estar habilitados **na criação/alteração da reserva** para gerar pendências. `ALLOW_EXTERNAL_SEND=false` transforma pendências processadas em **“Simulada — não enviada”**, sem chamar os provedores. Ativar envio posteriormente não reenvia registros simulados automaticamente.

## Processar notificações

Execute no mesmo ambiente e com o mesmo banco do processo web:

```powershell
.\.venv\Scripts\python.exe manage.py process_notifications
# Processamento limitado, útil para demonstração ou agendador do sistema:
.\.venv\Scripts\python.exe manage.py process_notifications --once
```

Em produção, mantenha o worker supervisionado ou agende `--once` a cada minuto. Os horários e resultados são persistidos no PostgreSQL; reiniciar não perde pendências. Um lote de `--once` processa até 100 itens. Não há agendamento dependente do navegador.

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

SQLite executa os testes funcionais, mas pula os testes específicos de integridade/concorrência PostgreSQL. Para execução completa, configure um PostgreSQL **exclusivo de testes**, com usuário autorizado a criar o banco `test_<POSTGRES_DB>`:

```powershell
$env:DATABASE_ENGINE='postgresql'
$env:POSTGRES_HOST='127.0.0.1'
$env:POSTGRES_PORT='5432'
$env:POSTGRES_DB='equipamentos_testes'
$env:POSTGRES_USER='equipamentos_testes'
# Forneça POSTGRES_PASSWORD por configuração segura do processo.
.\.venv\Scripts\python.exe -m pytest -q
```

Não aponte os testes para o ambiente de produção. Todos os acessos AD, SMTP e Slack dos testes são substituídos por mocks; nenhum teste faz envio externo.

## Limitações reais

- Validação corporativa de AD/SMTP/Slack e homologação do Compose/HTTPS ainda dependem da infraestrutura da empresa.
- SQLite é apenas demonstração; **não oferece a garantia de concorrência da implantação PostgreSQL**.
- O seletor de responsável administrativo lista usuários que já entraram na aplicação; não há sincronização em massa do AD.
- Slack envia ao canal da TI. Mensagens diretas e mapeamento de usuários Slack não estão implementados.
- Entrega SMTP não pode garantir exatamente uma vez após falha ambígua de rede. Há deduplicação na aplicação, Message-ID estável e identificação do envio Slack, sem prometer garantia dos provedores.
- Bloqueios conflitantes são recusados; a TI deve ajustar/cancelar reservas antes de bloquear. Sem aprovação prévia ou remanejamento automático.
- Concluir antecipadamente um empréstimo preserva a ocupação original da agenda como medida conservadora; ele aparece fisicamente devolvido. Liberação antecipada automática não está implementada.
- Calendário atualiza na navegação, mudança de filtro e retorno à aba; não há atualização por WebSocket entre navegadores.
- Política de retenção de dados pessoais e metas de recuperação precisam ser homologadas pela empresa.

Não publique esta aplicação na internet como parte da configuração inicial. A proposta de implantação atende apenas à rede interna.

Configuração do Slack no servidor: [guia passo a passo](deploy/ubuntu24/ATUALIZAR-SLACK.md).

Perfil da TI com foto e nome de exibição local: [instalação e uso](deploy/ubuntu24/ATUALIZAR-PERFIL-FOTO.md). Avatares são armazenados no banco e incluídos no backup PostgreSQL; não exigem pasta pública de uploads.

Equipe online, Central de avisos e Manutenção em Equipamentos: [atualização cumulativa](deploy/ubuntu24/ATUALIZAR-EQUIPE-TI.md). Presença é aproximada por comunicação do navegador, exclusiva da TI, com expiração de 75 segundos sem comunicação e respeito às sessões do AD.

Presença rápida: atualiza a cada cinco segundos e avisa fechamento de abas; [comandos e limites](deploy/ubuntu24/ATUALIZAR-PRESENCA-RAPIDA.md).


Recorte local de fotos e banners, cartão da equipe e indicador de digitação: [instalação e ajuste do Nginx](deploy/ubuntu24/ATUALIZAR-PERFIL-BANNER-DIGITACAO.md).

Devolução efetiva libera a agenda e mantém o histórico: [atualização e correção de devoluções anteriores](deploy/ubuntu24/ATUALIZAR-DEVOLUCAO-AGENDA.md).

Agendamento direto pelos cartões e campo interno Local de utilização: [atualização cumulativa](deploy/ubuntu24/ATUALIZAR-AGENDAMENTO-LOCAL.md).

Calendário contínuo, reconciliação de bloqueios antigos e retorno aos equipamentos: [atualização cumulativa](deploy/ubuntu24/ATUALIZAR-CALENDARIO-CONTINUO.md).

Reservas pelo cabeçalho do dia, com data e equipamento preenchidos no formulário: [atualização cumulativa](deploy/ubuntu24/ATUALIZAR-RESERVA-POR-DIA.md).

Limpeza de caches e pacotes antigos, com instrucoes para o servidor: [limpeza revisada](deploy/ubuntu24/LIMPEZA.md).

Painel da TI com quatro indicadores principais e expansao dos demais: [atualizacao](deploy/ubuntu24/ATUALIZAR-INDICADORES.md).

Movimento suave no login compartilhado e nas telas da TI: [atualizacao e validacao](deploy/ubuntu24/ATUALIZAR-MOVIMENTO-TI.md).

Tema preto exclusivo da TI e remocao do chat de teste (historico preservado): [atualizacao](deploy/ubuntu24/ATUALIZAR-TI-PRETO-SEM-CHAT.md).

Atualizacao visual: superficies da TI em preto/grafite neutro e animacoes tambem nas telas do colaborador, no mesmo pacote [tema e movimento](deploy/ubuntu24/ATUALIZAR-TI-PRETO-SEM-CHAT.md).

Relatorios da TI com filtros, resumo por equipamento, CSV completo e equipe na lateral: [instalacao e uso](deploy/ubuntu24/ATUALIZAR-RELATORIOS.md).

### Acessórios na reserva

Seleção opcional de Cabo HDMI, Mouse e Outro, com descrição opcional de até 500 caracteres. A TI consulta as solicitações nos detalhes; também aparecem nas notificações habilitadas e no CSV. Não há estoque ou garantia de disponibilidade de acessórios. Atualização: [guia de acessórios](deploy/ubuntu24/ATUALIZAR-ACESSORIOS.md).

### Termo de empréstimo e impressão

A reserva coleta ramal. Na retirada, a TI escolhe imprimir ou somente gerar o termo em PDF. O documento preserva nomes completos, dados e data real da retirada; matrícula e assinaturas permanecem em branco. Os PDFs e a fila persistem no PostgreSQL. A impressão direta exige CUPS e PRINT_ENABLED=true, separado de SMTP/Slack e bloqueado em demonstração. Configuração e atualização: [guia de termos e impressão](deploy/ubuntu24/ATUALIZAR-TERMOS-IMPRESSAO.md).

### Status dos equipamentos nos cards

Início da TI e do colaborador mostra Disponível, Pronto para retirada, Em uso (com previsão), atraso e manutenção conforme o estado atual. A previsão inclui preparação e compromissos consecutivos; a devolução física continua obrigatória. Ramal aparece no topo do formulário para ambos os perfis. [Atualização e regras dos status](deploy/ubuntu24/ATUALIZAR-CARDS-STATUS.md).
