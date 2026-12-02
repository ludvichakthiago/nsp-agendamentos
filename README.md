# 🗓️ Agendamento de Equipamentos

**Da reserva à devolução: controle do empréstimo de equipamentos em uma única aplicação.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Aplicação web em português para consultar disponibilidade, reservar equipamentos e registrar sua retirada e devolução. A equipe de TI acompanha o ciclo do empréstimo, administra o catálogo e mantém o histórico das operações.

> **Exemplo público:** contas, patrimônios, documentos e configurações são fictícios. A demonstração roda localmente e bloqueia o envio de mensagens externas.

## ✨ Funcionalidades

- Catálogo de equipamentos com disponibilidade e calendário.
- Criação, edição e cancelamento de reservas com validação de conflitos.
- Consulta das próprias reservas e histórico.
- Painel administrativo para equipamentos, reservas e manutenções.
- Registro de retirada, devolução, condições do equipamento e atrasos.
- Prorrogação pela TI com justificativa e nova validação de conflitos.
- Geração de termo de empréstimo em PDF com modelo demonstrativo.
- Autenticação LDAP/LDAPS e autorização administrativa por grupo.
- Notificações por e-mail e Slack com fila persistente e registro de falhas.
- Auditoria de alterações, interface responsiva e temas Claro e Escuro.

## 🔄 Fluxo de uso

```mermaid
flowchart LR
    C[Consultar catálogo e agenda] --> R[Reservar período disponível]
    R --> T[TI registra a retirada]
    T --> D[TI registra a devolução]
    R --> N[Notificações e lembretes]
    T --> H[Histórico e auditoria]
    D --> H
```

A disponibilidade é validada no servidor. Reservas, manutenções e mudanças de período passam pelas regras de conflito; operações administrativas registram as justificativas exigidas pelo fluxo.

## 🛠️ Tecnologias e banco de dados

| Camada | Tecnologia | Responsabilidade |
| --- | --- | --- |
| Backend | Python + Django 5.2 | Regras, autenticação, formulários e rotas |
| Interface | Templates Django, HTML, CSS e JavaScript | Catálogo, agenda e painéis |
| Produção | PostgreSQL + `psycopg` | Dados e integridade relacional |
| Demonstração | SQLite | Execução local sem servidor de banco |
| Diretório | `ldap3` | LDAP/LDAPS e Active Directory |
| Servidor WSGI | Waitress | Execução da aplicação |
| Estáticos | WhiteNoise | Recursos da interface |
| Documentos | ReportLab, pypdf e Pillow | Geração e manipulação de PDF |
| Testes | pytest + pytest-django | Regras, permissões e integrações |

**Produção usa PostgreSQL; a demonstração usa SQLite.** O banco armazena equipamentos, reservas, manutenções, auditoria e a fila de notificações. Testes específicos de integridade e concorrência PostgreSQL são ignorados no SQLite.

As notificações usam uma **outbox transacional no próprio banco**, processada por um worker separado. O fluxo dispensa Redis e Celery.

## 🚀 Executar a demonstração

Pré-requisito: **Python 3.12 ou superior**, com pip. No Windows, execute na pasta do projeto:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

```powershell
.\.venv\Scripts\python.exe scripts\start_demo.py
```

Abra **http://127.0.0.1:8000**. A tela oferece identidades fictícias de usuário e TI. O inicializador prepara o banco, carrega os dados demonstrativos, coleta os estáticos e inicia Waitress.

O modo demo não depende de AD, não altera `.env` e força `ALLOW_EXTERNAL_SEND=false`. Para encerrar, pressione **Ctrl+C**. Para outra porta, use `scripts\start_demo.py --port 8010`.

Em Linux/macOS, substitua o executável dos comandos por `.venv/bin/python` após criar o ambiente virtual.

## 🧩 Implantação e integrações

```mermaid
flowchart LR
    U[Navegador] --> N[Nginx]
    N --> W[Waitress / Django]
    W --> P[(PostgreSQL)]
    W --> A[Active Directory · LDAP/LDAPS]
    P --> Q[Worker de notificações]
    Q --> E[SMTP / Slack]
```

Adapte `.env.example` para seu ambiente. Produção exige `APP_ENV=production`, `AUTH_MODE=ldap`, `DATABASE_ENGINE=postgresql`, segredo de sessão apropriado e hosts permitidos explícitos. A aplicação recusa modo demo e SQLite em produção.

O worker usa o mesmo banco e configuração do processo web. Na demonstração, notificações processadas ficam registradas como simuladas, sem envio aos provedores.

## 📁 Organização

```text
config/                  Configurações, rotas e WSGI
core/models.py           Entidades e integridade dos dados
core/services.py         Regras e transações das reservas
core/authentication.py   Autenticação e privilégios
core/notifications.py    Outbox e canais de envio
core/migrations/         Evolução do banco
templates/ + static/     Interface e calendário
scripts/start_demo.py    Inicializador da demonstração
tests/                   Testes automatizados
deploy/ + docs/          Implantação e documentação
```

## ✅ Testes

Com as dependências de desenvolvimento instaladas:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

```powershell
.\.venv\Scripts\python.exe manage.py check
```

AD, SMTP e Slack são substituídos por mocks nos testes. Para os cenários específicos do PostgreSQL, siga o [guia técnico](PROJECT_GUIDE.md) e utilize um banco exclusivo de testes.

## 📚 Documentação

- [Guia técnico completo](PROJECT_GUIDE.md)
- [Arquitetura e regras](docs/ARQUITETURA.md)
- [AD e notificações](docs/INTEGRACOES.md)
- [Operação e backup](docs/OPERACAO.md)
- [Implantação no Ubuntu 24.04](deploy/ubuntu24/LEIA-ME.md)
- [Limites do exemplo público](PUBLICATION.md) e [substituição de dados](SANITIZATION.md)

Os domínios `example.test` e os endereços TEST-NET são ilustrativos. Bancos locais, credenciais e arquivos `.env` reais devem permanecer fora do Git.

**Publicar código no GitHub não implanta a aplicação no ambiente de produção.**

