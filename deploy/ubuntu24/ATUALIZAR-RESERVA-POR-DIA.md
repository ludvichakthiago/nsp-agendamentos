# Calendario de um equipamento por vez

Grade de horarios restaurada na semana e no dia. Na semana, o filtro permite selecionar um equipamento por vez. Nas visoes Mes e Dia, a opcao Todos os equipamentos esta disponivel. Ao voltar para Semana com Todos selecionado, o ultimo equipamento individual e restaurado. Mantidos os botoes Reservar no cabecalho e a visao mensal.

Ao clicar, o formulário recebe o **dia selecionado** e o **equipamento filtrado**. Para um dia futuro, sugere retirada às 9h e devolução às 10h. No mesmo dia da antecedência mínima, usa o maior horário entre 9h e o mínimo calculado pelo servidor; a devolução sugerida é uma hora depois, podendo atravessar a meia-noite. Os horários podem ser ajustados antes da confirmação, que continua revalidando conflitos e regras no backend.

Datas anteriores à antecedência mínima ficam desabilitadas no calendário. Uma URL manual com data passada não permite contornar as regras de confirmação. O preenchimento usa America/Sao_Paulo no servidor, sem depender do relógio ou do fuso do navegador. Links antigos com horários explícitos continuam funcionando.

## PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-reserva-por-dia-update.tar.gz" "PROJECT_DIR\dist\hnsp-reserva-por-dia-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## PuTTY

Pacote cumulativo dos fontes da aplicação. Não há migração nova específica desta mudança, nem alteração de segredos ou do Nginx. Migrações anteriores pendentes serão aplicadas pelo Django.

```bash
cd /tmp
sha256sum -c hnsp-reserva-por-dia-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez e pare se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-reserva-dia-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-reserva-dia-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-reserva-por-dia-update.tar.gz -C /opt
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py reconcile_agenda
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
```

Use Ctrl+F5. Filtre um equipamento, clique em Reservar no cabeçalho de um dia futuro e confira equipamento, retirada e devolução preenchidos. Teste também o dia atual, a visão mensal e a antecedência mínima configurada. O botão inicia o formulário; não confirma reserva automaticamente nem presume que o dia esteja livre.

Para recuar, pare os serviços, restaure os fontes salvos, publique novamente os estáticos e reinicie. A correção de bloqueios terminais antigos feita por `reconcile_agenda` não deve ser desfeita em lote: podem existir novas reservas nos períodos liberados. Considere dados posteriores antes de restaurar um backup integral do banco.
