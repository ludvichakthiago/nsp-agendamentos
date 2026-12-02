# Validação, evidências e pendências

## Evidências executadas nesta entrega

- Python 3.12 e Django 5.2; migrações aplicadas do zero em SQLite e PostgreSQL.
- Suíte final: **118 testes passaram no PostgreSQL local**, incluindo concorrência de reservas, concorrência de workers e restrição de banco. SQLite: **115 passaram**, três específicos de PostgreSQL foram pulados.
- LDAP válido/inválido/indisponível, grupo administrativo por DN, grupos aninhados, TLS e revalidação testados com mocks.
- SMTP/Slack: mocks de transporte, falha temporária, retries, deduplicação, lembretes, reagendamento, cancelamento e recuperação de lease.
- Testes HTTP de autorização por objeto, rotas administrativas, CSRF, logout, criação com revisão, cancelamento e preservação de patrimônio.
- `manage.py check`, `check --deploy` com configuração de produção fictícia e sem rede externa, verificação de migrações pendentes e sintaxe JavaScript.
- Navegador local: login demonstrativo, painel, seleção pelo calendário, revisão e confirmação persistida, filtro de equipamento, visualizações mensal/semanal/diária, visualização da reserva na agenda e logout.
- Layout móvel a 390 × 844: página sem transbordamento horizontal; grade do calendário com rolagem própria.

Os binários PostgreSQL de testes foram baixados do pacote público `@embedded-postgres/windows-x64` e mantidos apenas em `.tools/`, ignorado pelo Git, com cluster descartável em loopback. Nenhum serviço Windows foi instalado. O ambiente de produção proposto usa PostgreSQL 17 e precisa passar por sua própria homologação.

Há dois avisos de depreciação na dependência ldap3/pyasn1 (`tagMap` e `typeMap`); não impediram os testes. Devem ser acompanhados ao atualizar dependências.

Capturas: [painel demonstrativo](screenshots/painel.png) e [calendário demonstrativo](screenshots/calendario.png). A reserva exibida é fictícia e existe apenas no banco local de demonstração. Duas notificações de confirmação foram processadas em modo simulado, sem chamadas externas.

## Cobertura relevante

| Área | Evidência |
|---|---|
| Concorrência | Duas threads/duas conexões PostgreSQL disputam o mesmo equipamento: uma confirmação e um conflito |
| Banco | Inserção direta sobreposta em Occupancy falha pela restrição PostgreSQL |
| Limites dos intervalos | Sobreposição, contenção, consecutivas e preparação configurada |
| Operação física | Retirada e devolução explícitas, atraso, não retirada e bloqueio de segunda retirada sem devolução |
| Persistência | Falha ao gravar outbox reverte reserva, ocupação e auditoria |
| Autorização | Perfil somente no backend, operações TI recusadas ao usuário, edição/cancelamento de terceiros recusados |
| Integrações | Adaptadores testados com mocks; indisponibilidade não ativa demo nem impede persistir reserva por falha de canal |
| Notificações | Versões antigas invalidadas, lembretes vencidos descartados, leases recuperados sem estado em memória |
| Patrimônio | Texto `000004` preservado na migração, edição e interface |

## Pendências para operação corporativa

1. Confirmar infraestrutura, DNS interno, certificado HTTPS e local real de retirada.
2. Configurar AD, CA e conta de consulta; homologar DN/grupos aninhados e revalidação com contas autorizadas.
3. Configurar SMTP e Slack; obter autorização específica e validar os envios reais no destino.
4. Executar Compose e os testes na versão PostgreSQL escolhida para produção.
5. Executar restauração real de backup e medir RPO/RTO.
6. Aprovar retenção de dados pessoais e política operacional de antecedência/preparação/cancelamento.
7. Revisar acessibilidade com tecnologias assistivas e realizar teste de aceitação com a equipe de TI.

A implementação local não deve ser descrita como integração corporativa concluída antes dessas validações.

## Agenda semanal e retirada antecipada

Validado no navegador: Semana como visão inicial, troca para Mês e formulário com justificativa de antecipação obrigatória. A suíte verifica antecipação com ajuste atômico de agenda, auditoria, aviso de alteração e invalidação de lembrete; recusa conflito, manutenção no trecho antecipado, falta de justificativa, usuário sem perfil TI, versão antiga e retirada após o fim. Também verifica rollback integral após falha de persistência. Capturas: `screenshots/hnsp-agenda-semanal.png` e `screenshots/hnsp-retirada-antecipada.png`.
