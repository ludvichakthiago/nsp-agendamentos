# Calendário com blocos contínuos e correção de ocupações

Pacote cumulativo dos fontes da aplicação. Mantém as melhorias anteriores e corrige a disponibilidade, a apresentação semanal/diária e o botão de retorno.

## Alterações

- **Voltar aos equipamentos** ficou maior, com fundo, borda, sombra leve e ícone de seta destacado.
- Cada reserva aparece como um único bloco por dia na semana/dia, proporcional ao início e ao fim, inclusive minutos. Não repete o nome em cada hora. Quando atravessa a meia-noite, há um segmento contínuo em cada dia ocupado, com as datas completas no período e nos detalhes do bloco.
- Reservas simultâneas de equipamentos diferentes ficam lado a lado. Períodos consecutivos usam o intervalo de fim exclusivo, sem sobreposição artificial. Visões mensal/semanal/diária, filtros e seleção de períodos continuam disponíveis.
- A API ignora ocupações remanescentes de reservas canceladas, não retiradas e efetivamente devolvidas. Quando há preparação configurada, mostra somente o intervalo real de preparação. Reservas concluídas sem data de devolução ficam como **Conferência pendente**, sem adivinhar uma devolução.
- Reservas confirmadas com período já encerrado aparecem como histórico, em cinza, e não como **Reservado**. O status físico não muda automaticamente. Empréstimos em uso e atrasados continuam sendo tratados como pendência física.
- O contador informa **registros no período consultado**, sem confundir histórico da semana com equipamentos reservados agora.
- O comando `reconcile_agenda` corrige os bloqueios antigos no banco, sem apagar reservas, alterar histórico, enviar notificações ou remover manutenção/reservas válidas. A confirmação de novas reservas também reconcilia estados terminais sob o lock do equipamento antes de validar conflitos.
- Não há mutação de dados ao abrir a API do calendário. A apresentação não substitui as restrições de concorrência do servidor e do PostgreSQL.

## PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-calendario-continuo-update.tar.gz" "PROJECT_DIR\dist\hnsp-calendario-continuo-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## PuTTY

```bash
cd /tmp
sha256sum -c hnsp-calendario-continuo-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez; pare se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-calendario-continuo-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-calendario-continuo-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-calendario-continuo-update.tar.gz -C /opt
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py reconcile_agenda
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl status hnsp-web hnsp-worker --no-pager
```

Não há migração nova específica desta correção. O pacote contém migrações anteriores; o Django aplica somente as pendentes. Não altera o arquivo real de ambiente nem a configuração ativa do Nginx. Não pule `reconcile_agenda`: ele corrige bloqueios legados que podem ter permanecido de devoluções anteriores.

## Validação

Todos devem usar Ctrl+F5. Confira uma reserva de várias horas como um bloco único no dia. Teste eventos consecutivos, equipamentos diferentes no mesmo horário, uma reserva atravessando a meia-noite, os filtros e a visão mensal.

Registre uma devolução real autorizada e confirme que o restante do período é liberado; com preparação configurada, aguarde esse intervalo. Confira reservas antigas devolvidas/canceladas e teste um novo agendamento no espaço liberado. Se ainda aparecer um registro, confira a data exibida e os detalhes: reservas futuras válidas e manutenções não são removidas pela correção. Empréstimos sem devolução efetiva não devem ser liberados para aparentar disponibilidade.

## Recuperação

Para recuar o código, pare os serviços, restaure o backup de fontes, publique estáticos e reinicie. Não reative indiscriminadamente bloqueios antigos corrigidos, pois novas reservas podem ter sido criadas nesses períodos. Guarde o backup PostgreSQL e considere alterações posteriores antes de restaurar o banco inteiro.
