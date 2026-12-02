# Agenda semanal e retirada antecipada com justificativa

Disponibilidade agora abre em **Semana**, com botões **Mês** e **Dia**. A grade tem rolagem própria e abre às 7h, mantendo as 24 horas acessíveis. Filtro de equipamento, validação no backend e proteção dos dados de terceiros permanecem ativos.

## Retirada antecipada

A TI abre a reserva e escolhe **Registrar retirada**. Se a retirada prevista estiver no futuro, o campo **Justificativa da retirada antecipada** passa a ser obrigatório. Ao confirmar com condições do equipamento e justificativa:

- O início previsto passa a ser o horário real dessa operação, incluindo a data quando necessário.
- A devolução prevista permanece igual.
- O período antecipado é validado contra outras reservas, manutenção e empréstimos abertos.
- Reserva, ocupação da agenda, movimento físico e auditoria são gravados juntos.
- O histórico guarda início anterior/novo, operador e justificativa.
- O lembrete pendente é invalidado e o aviso de alteração é enfileirado nos canais habilitados.

Justificativa não permite ignorar conflito ou manutenção. Se ocorrer falha, nenhuma parte da retirada é persistida. O usuário comum continua sem permissão para registrar movimentações físicas. Retirada após o fim da reserva exige ajuste administrativo da devolução antes da operação.

Este pacote inclui também a aceitação do minuto atual com antecedência zero e o modo escuro dos indicadores da TI, evitando regressão de instalações com atualizações anteriores.

## Instalar no Ubuntu

Copie `hnsp-agenda-retirada-update.tar.gz` e seu arquivo `.sha256` para `/tmp`. No PuTTY:

```bash
cd /tmp
sha256sum -c hnsp-agenda-retirada-update.tar.gz.sha256
```

Após `OK`, crie um backup dos diretórios de código e interface alterados:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-agenda-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp core static templates
sudo tar -xzf /tmp/hnsp-agenda-retirada-update.tar.gz -C /opt
cd /opt/hnsp
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py check
```

Se o check terminar sem erros:

```bash
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py collectstatic --noinput
sudo systemctl start hnsp-web hnsp-worker
```

Se algum comando falhar, pare para diagnóstico antes de prosseguir. Não há novas dependências nem migrações de banco. Configuração externa, PostgreSQL e LDAP não são substituídos. Recarregue a página com Ctrl+F5 e valide Semana/Mês e uma retirada antecipada autorizada pela TI.
