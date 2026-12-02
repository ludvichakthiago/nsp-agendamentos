# Arquitetura, dados e regras

## Componentes

```mermaid
flowchart LR
  U[Navegador na rede interna] --> P[Nginx / HTTPS]
  P --> W[Django / Waitress]
  W --> D[(PostgreSQL)]
  W --> A[Active Directory / LDAP ou LDAPS]
  J[Worker supervisionado] --> D
  J --> M[SMTP corporativo / TLS]
  J --> S[Slack / HTTPS / canal da TI]
```

Os componentes externos só são usados quando configurados. O worker não participa do tempo de resposta da confirmação de reservas.

## Modelo

```mermaid
erDiagram
  USER ||--o{ RESERVATION : responsavel
  EQUIPMENT ||--o{ RESERVATION : reservado
  EQUIPMENT ||--o{ OCCUPANCY : ocupa
  RESERVATION o|--|| OCCUPANCY : periodo
  RESERVATION ||--o{ MOVEMENT : movimentacao
  RESERVATION ||--o{ NOTIFICATION : evento
  USER ||--o{ AUDIT : autor
```

`Occupancy` representa reserva ou manutenção no mesmo espaço de concorrência. Manutenção não tem reserva associada. Um registro cancelado/inativado não participa da restrição de sobreposição. `Reservation` guarda nome e departamento no momento da reserva, além do vínculo estável com o usuário. Identificador interno sequencial é apresentado como `RES-00001`.

`Equipment.asset_tag` é `varchar` único; nunca é convertido em número. Relacionamentos de histórico usam `PROTECT`. A interface permite desativação, não exclusão.

## Conflitos e transações

PostgreSQL usa `btree_gist` e a restrição `no_equipment_overlap`, definida pela migração 0003:

```sql
EXCLUDE USING gist (
  equipment_id WITH =,
  tstzrange(starts_at, ends_at, '[)') WITH &&
) WHERE (active)
```

O banco impede sobreposição mesmo se um código ignorar a consulta prévia. Os serviços também bloqueiam a linha do equipamento durante criação/alteração, validam status e retornam mensagem de conflito ao usuário. Reservas consecutivas são aceitas. Quando configurado, o intervalo de preparação é acrescentado ao final da ocupação de uma reserva.

`version` é enviada nos formulários e comparada sob bloqueio de linha. Um formulário antigo não sobrescreve uma operação recente. Equipamentos usam `updated_at` como revisão. Alterar/cancelar reserva invalida as pendências antigas e grava novas notificações dentro da mesma transação. Qualquer falha de persistência desfaz reserva, ocupação, auditoria e outbox juntos.

## Fluxo físico

```mermaid
stateDiagram-v2
  [*] --> Confirmada
  Confirmada --> EmUso: TI registra retirada
  Confirmada --> Cancelada: cancelamento com motivo
  Confirmada --> NaoRetirada: TI registra ausência com motivo
  EmUso --> Concluida: TI registra devolução
```

A passagem do tempo não executa transições. Atraso é uma propriedade de `EmUso` com devolução prevista ultrapassada. Existe restrição única parcial para impedir dois empréstimos físicos abertos do mesmo equipamento. Uma reserva futura pré-existente não autoriza retirada enquanto o equipamento continuar emprestado. Empréstimo atrasado bloqueia novas reservas até devolução; o painel sinaliza a condição.

Em uso, somente administrador pode alterar finalidade/observações/devolução prevista, com justificativa; não pode mudar a retirada prevista nem encerrar o empréstimo por edição de data. A nova devolução deve estar no futuro e não conflitar com a agenda. Registrar devolução continua sendo uma operação separada.

Retirada dentro do período ocorre normalmente. A TI pode antecipar em uma única operação com justificativa obrigatória: o início previsto e a ocupação passam ao horário da retirada, após revalidar conflitos e manutenção, sem alterar a devolução. O histórico preserva o início anterior e a justificativa. Não retirada só pode ser registrada após o horário de retirada. A devolução efetiva libera o restante da agenda, preservando datas previstas e histórico da reserva. Sem preparação, a ocupação fica inativa. Com preparação, o bloqueio é limitado à devolução efetiva mais o intervalo configurado e ao fim previamente ocupado.

## Autorização e dados pessoais

O perfil vem da consulta servidor-servidor ao AD. `is_superuser` não é concedido pelo login. Há autorização tanto nas views quanto nos serviços de mutação. Usuário comum só consulta os detalhes e altera suas próprias reservas. O calendário de terceiros expõe equipamento, período e rótulo “Reservado”; não expõe responsável, finalidade, e-mail ou departamento.

Administradores acessam operações de TI, auditoria e falhas. Criar reserva em nome de outro usuário exige justificativa. O ator e o responsável ficam separados.

Sessões persistem no banco, expiram em oito horas por padrão e trocam o identificador no login. Logout exige POST e CSRF. Cookies em produção exigem HTTPS, HttpOnly e SameSite=Lax. Revalidação padrão ocorre a cada cinco minutos; se o AD não puder confirmar a identidade/perfil, a sessão termina e a operação é recusada.

O limite de entrada usa contadores persistidos, hashes da conta e da origem, janelas de 15 minutos, até dez tentativas por conta e 200 por origem. Sob proxy a origem pode ser compartilhada. Isso complementa, sem substituir, a política de bloqueio do AD e a proteção do proxy. Cabeçalhos de IP enviados pelo navegador não são confiados.

## Datas

Backend usa datetimes conscientes de fuso. PostgreSQL armazena `timestamptz`; Django usa UTC internamente e `America/Sao_Paulo` para formulários, mensagens e API do calendário. O calendário trabalha com datas civis de São Paulo, inclusive quando o navegador está em outro fuso. As comparações da grade usam as partes civis dos horários já convertidos pelo backend, sem presumir um offset fixo. Os rótulos de horário usam explicitamente `Intl.DateTimeFormat` com `America/Sao_Paulo`.

## Notificações e limites de entrega

As chaves únicas combinam reserva, versão, evento e canal. O worker reivindica uma pendência com token e lease persistidos. No PostgreSQL, `SELECT FOR UPDATE SKIP LOCKED` permite múltiplos workers. Antes de enviar, o worker bloqueia a reserva e a notificação, confere versão/status e descarta lembretes vencidos.

O envio ocorre com timeout enquanto os locks estão mantidos; por isso, cancelamento aguarda um envio que já passou pela revalidação. Depois que o cancelamento termina, um lembrete pendente não pode iniciar. Mensagens já aceitas pelo provedor não podem ser recolhidas.

Uma falha gera backoff exponencial de até uma hora e, por padrão, até cinco tentativas. Leases expirados são recuperados após reinício. Se o processo morrer depois da aceitação externa e antes do commit local, pode haver repetição no retry: exatamente uma vez não é garantido por SMTP. Esse caso deve ser investigado antes de reprocessamento manual.

O padrão `REMINDER_TARGET=return` agenda lembrete uma hora antes da devolução, preservado após retirada. `pickup` seleciona o comportamento anterior. Não são criados lembretes retroativos quando faltar até uma hora para o alvo. Canais desabilitados não geram notificações; `sync_reminders` pode reconciliar lembretes futuros de reservas abertas, sem recriar confirmações antigas. Registros simulados são terminais, distintos de envio bem-sucedido.

Referências técnicas: [restrições PostgreSQL no Django](https://docs.djangoproject.com/en/5.2/ref/contrib/postgres/constraints/), [ranges PostgreSQL](https://www.postgresql.org/docs/current/rangetypes.html), [TLS no ldap3](https://ldap3.readthedocs.io/en/latest/ssltls.html).
