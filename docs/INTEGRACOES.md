# Configuração e homologação das integrações

Não houve conexão ao AD corporativo, ao SMTP nem ao Slack durante a implementação. Exemplos de domínio usam `example.invalid`; os arquivos de ambiente deixam credenciais vazias. Nunca envie credenciais pelo chat, inclua-as no Git ou habilite logs de depuração do ldap3 em produção.

## Active Directory

| Variável | Conteúdo necessário |
|---|---|
| `AUTH_MODE` | `ldap` |
| `LDAP_HOST` | IP ou nome do controlador, sem esquema de URL; em LDAPS, deve corresponder ao certificado |
| `LDAP_SCHEME` | `ldap` para conexão sem TLS ou `ldaps` para TLS com validação de certificado; padrão geral `ldaps` |
| `LDAP_PORT` | Normalmente 389 para `ldap` e 636 para `ldaps`; quando omitida, segue o transporte escolhido |
| `LDAP_DOMAIN` | Sufixo UPN aceito pelo domínio |
| `LDAP_BASE_DN` | DN base da árvore consultada |
| `LDAP_ADMIN_GROUP_DN` | DN exato do grupo administrativo acordado com o administrador do AD |
| `LDAP_NESTED_GROUPS` | `true` para resolução transitiva pelo AD; `false` para associação direta |
| `LDAP_CA_FILE` | Caminho PEM da cadeia da CA corporativa, ou vazio para trust store do sistema |
| `LDAP_BIND_DN` / `LDAP_BIND_PASSWORD` | Conta de consulta somente leitura, utilizada na revalidação das sessões |
| `PRIVILEGE_RECHECK_SECONDS` | Intervalo máximo entre consultas durante uso da sessão; padrão 300 |

O login recebe `sAMAccountName` sem domínio. O bind usa `login@LDAP_DOMAIN` e a senha fornecida naquele pedido, exclusivamente em memória. Em seguida consulta `objectGUID`, `sAMAccountName`, `displayName`, `mail`, `department`, `userAccountControl` e o grupo. Não persiste a senha; o campo Django recebe senha inutilizável.

O identificador estável é o `objectGUID`. Contas desabilitadas são recusadas. O grupo administrativo é avaliado no servidor com filtro por DN. Para grupos aninhados, usa a regra AD `1.2.840.113556.1.4.1941`, nunca o nome de grupo enviado pelo navegador. Não consulta grupos locais do Windows.

O bind inicial pode consultar o próprio objeto com suas permissões normais do diretório. A conta de consulta faz a revalidação pelo GUID. Ela não precisa de permissões para alterar objetos, ler senhas ou administrar o domínio. Respostas ausentes/ambíguas, falha de grupo ou falha de rede/certificado não concedem acesso. Não há fallback LDAP→demo.

O transporte é escolhido explicitamente por `LDAP_SCHEME`. LDAP simples (`ldap`, porta 389) não usa certificado e envia credenciais sem criptografia até o AD. LDAPS (`ldaps`, porta 636) exige certificado válido para o hostname com CA confiável (`CERT_REQUIRED`). Não há fallback entre os transportes quando uma conexão falha. Referências LDAP automáticas estão desabilitadas para impedir encaminhamento de credenciais para outro servidor. Há timeouts de conexão e leitura.

### Homologação necessária com a equipe de AD

1. Confirmar transporte, acesso de rede, UPN e Base DN. Para LDAPS, confirmar também FQDN e cadeia PEM.
2. Confirmar o DN real do grupo administrativo e que ele é o grupo correto, não um grupo local nem outro grupo com nome semelhante.
3. Validar conta comum, administrador por associação direta e, se aplicável, administrador por grupo aninhado.
4. Remover um usuário do grupo e verificar perda do acesso administrativo após a revalidação.
5. Simular AD indisponível e verificar recusa de login e encerramento de sessão na revalidação. Em LDAPS, testar também certificado inválido, sem downgrade para LDAP simples.
6. Confirmar nome, e-mail e departamento retornados; o e-mail não é inferido a partir do login.

Essa validação precisa usar contas autorizadas pela empresa. O código e os testes com mocks não substituem essa etapa.

## E-mail corporativo

Habilite `EMAIL_ENABLED=true`. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, `SMTP_STARTTLS=true` e, quando necessário, `SMTP_USER`/`SMTP_PASSWORD`. STARTTLS usa validação da CA do sistema. Em produção, envio sem STARTTLS é recusado. O adapter atual usa SMTP com STARTTLS, **não SMTPS implícito na porta 465**; se a infraestrutura exigir SMTPS, será necessária uma extensão explícita do adapter.

O destinatário é o atributo `mail` do usuário autenticado. E-mail ausente/inválido resulta em pendência com falha/retry e não impede a reserva. A confirmação contém número, equipamento, patrimônio, responsável, retirada, devolução, local e link para a reserva.

Para validação real, combine com a TI um destinatário corporativo autorizado, habilite `ALLOW_EXTERNAL_SEND=true` apenas no ambiente de homologação acordado e confirme recebimento, horários e link. Não basta o código retornar sucesso para afirmar que a mensagem chegou à caixa de entrada.

## Slack

Habilite `SLACK_ENABLED=true`. Configure `SLACK_BOT_TOKEN` e `SLACK_CHANNEL_ID`. A aplicação usa `chat.postMessage` por HTTPS e confere o campo `ok` da resposta. Configure o aplicativo Slack com permissão `chat:write` e inclua o bot no canal da TI, conforme as políticas da organização.

Mensagens são enviadas ao **canal da TI**, com texto simples e sem resolver usuários por e-mail. **Não há mensagens diretas ou mapeamento Slack↔AD nesta versão.** Se isso for requerido depois, o mapeamento deverá ser uma configuração explícita, sem assumir que `mail` identifica uma conta Slack.

Antes de enviar uma mensagem real, obtenha autorização para o canal de homologação e a finalidade do envio. Inspecione permissões do app, canal, resposta `ok` e a mensagem no Slack. Nunca imprima o token, o corpo HTTP bruto com autorização ou respostas brutas do provedor nos logs.

Referência: [documentação oficial de chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/).

## Worker e operação

- `EMAIL_ENABLED`/`SLACK_ENABLED` determinam quais pendências são geradas na criação/alteração da reserva.
- `ALLOW_EXTERNAL_SEND=false` impede chamadas aos dois provedores, mesmo com os canais habilitados.
- Confirmação e lembrete são persistidos junto com a reserva, não no navegador.
- O padrão `REMINDER_TARGET=return` agenda uma hora antes da devolução, inclusive em uso. `pickup` mantém o lembrete de retirada. Se faltar até uma hora para o horário-alvo, não cria lembrete retroativo.
- Alteração invalida pendências antigas e agenda eventos da nova versão; cancelamento invalida o lembrete e agenda aviso de cancelamento.
- Tentativas automáticas têm backoff e limite. Reprocessamento manual exige administrador, falha ainda válida e justificativa.
- Lembretes vencidos, cancelados ou concluídos são descartados. O lembrete de devolução permanece válido em uso.
- Desabilitar um canal depois da criação impede o envio: a pendência registra `channel_disabled` e segue o limite de tentativas.
- Habilitar canais depois não gera confirmações retroativas. `sync_reminders` reconcilia lembretes de reservas abertas sem chamar provedores.
- Um registro simulado não vira envio real automaticamente. Crie um evento de homologação novo e autorizado para testar os provedores.

O painel mostra rótulos em português e resultados por canal. Não armazena credenciais nem respostas brutas dos provedores.

Guia para Ubuntu e validação sem mensagens: [Slack e devolução](../deploy/ubuntu24/ATUALIZAR-SLACK.md). `check_slack` usa `auth.test`; não confirma a permissão de postagem nem a participação no canal.
