# Devolução libera o calendário

O comportamento anterior concluía o empréstimo físico, mas mantinha o bloqueio da agenda até o fim previsto. Agora, registrar a devolução efetiva pela TI libera o restante do período, mantendo a reserva concluída, as datas previstas, os movimentos e a auditoria no histórico.

Com `PREPARATION_MINUTES=0` (padrão), a ocupação fica inativa e deixa de aparecer no calendário, permitindo outra reserva no período liberado. Outras reservas e manutenções permanecem intactas. Equipamento em uso nunca é liberado automaticamente só porque chegou a hora.

Se houver preparação configurada, o bloqueio pode permanecer até a devolução real mais esse intervalo, sem ultrapassar o fim do bloqueio que já existia. Uma devolução atrasada não expande bloqueios contra reservas futuras nem impede registrar a devolução. As regras de conflito e concorrência continuam no servidor e no banco.

A agenda aberta consulta novamente a cada 15 segundos enquanto visível, preservando a posição de rolagem. Também atualiza ao voltar para a janela. A atualização periódica aguarda quando o foco do teclado está dentro da grade; mude o foco ou atualize para consultar imediatamente.

## PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-devolucao-agenda-update.tar.gz" "PROJECT_DIR\dist\hnsp-devolucao-agenda-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## PuTTY

```bash
cd /tmp
sha256sum -c hnsp-devolucao-agenda-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez e pare se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-devolucao-agenda-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-devolucao-agenda-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp core/services.py static/calendar.js
sudo tar -xzf /tmp/hnsp-devolucao-agenda-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py reconcile_returns
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
```

Não há migração, nova dependência, alteração no Nginx ou nas configurações do Slack. O comando **reconcile_returns** corrige as devoluções já registradas que ainda têm bloqueio ativo. É idempotente, só trata reservas concluídas com data de devolução efetiva, não altera reservas/histórico e não envia mensagens. Não tenta adivinhar devoluções de empréstimos ainda em uso.

Depois de Ctrl+F5, confira o equipamento devolvido na Disponibilidade e seu histórico em Reservas. Faça uma reserva no período liberado para confirmar a regra. Se outro agendamento ou manutenção ocupar o mesmo equipamento, essa ocupação continua impedindo a reserva.

Para recuar o código, pare os serviços, restaure o backup de fontes e publique estáticos antes de reiniciar. Os bloqueios liberados não devem ser reativados em lote, pois novas reservas podem ter sido feitas nesses períodos. Guarde o backup PostgreSQL, considerando alterações posteriores antes de restaurar todo o banco.
