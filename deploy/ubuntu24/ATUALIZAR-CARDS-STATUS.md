# Ramal para todos e status atual nos cards

## Funcionalidades

O campo Ramal permanece obrigatório e compartilhado entre TI e colaborador na criação e edição da reserva. Agora aparece no topo, ao lado do equipamento (em telas pequenas fica logo abaixo). É preservado na confirmação, nos detalhes, no termo e nos avisos. Não depende de permissão administrativa.

Os cards da tela Início dos dois perfis mostram:

- Disponível: equipamento ativo, sem empréstimo físico aberto, bloqueio atual ou reserva no período atual. Reservas futuras não tornam o equipamento ocupado agora.
- Pronto para retirada: reserva confirmada cujo período já iniciou e ainda não terminou, sem entrega registrada. Não revela nome, contato, local de uso ou finalidade de outro colaborador.
- Em uso: retirada física registrada pela TI, até a devolução. Mostra disponibilidade prevista considerando a devolução prevista, preparação configurada e a continuidade de reservas/manutenção já agendadas.
- Devolução em atraso: permanece Em uso e informa que aguarda a TI, sem divulgar uma data passada como liberação futura.
- Em manutenção: status de manutenção ou bloqueio de manutenção no momento.
- Indisponível no momento: período residual de preparação/bloqueio da agenda, com previsão de liberação quando conhecida.

A disponibilidade é uma previsão, sujeita à devolução e conferência física. Equipamentos ativos continuam permitindo abrir o agendamento para escolher um período futuro; os bloqueios transacionais de conflitos permanecem. Os status são recalculados ao abrir ou atualizar a página; não há polling ou WebSocket novo. A consulta é feita em lote, sem consulta adicional por card e sem alterar dados por GET.

As tags possuem cores próprias no modo claro e escuro de ambos os perfis. A TI continua vendo os indicadores e o colaborador continua vendo suas próprias reservas. Não há migração nova específica para os cards.

O pacote é completo e cumulativo, incluindo o termo original aprovado com X centralizado. O servidor não foi atualizado automaticamente.

## 1. Windows — PowerShell

```powershell
scp "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz" "PROJECT_DIR\dist\hnsp-ubuntu24-8082.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## 2. Servidor — PuTTY

Execute um comando por vez e pare se houver erro. Não coloque barras invertidas no final. O checksum precisa retornar OK antes de continuar.

```bash
cd /tmp
sha256sum -c hnsp-ubuntu24-8082.tar.gz.sha256
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o postgres -g postgres -m 0700 /dados/hnsp/backups
sudo -u postgres pg_dump -h /var/run/postgresql -p 5433 -Fc -f /dados/hnsp/backups/antes-status-cards-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /dados/hnsp/backups/fontes
sudo tar -czf /dados/hnsp/backups/fontes/antes-status-cards-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-ubuntu24-8082.tar.gz --strip-components=1 -C /opt/hnsp
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check_printer
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl is-active hnsp-web hnsp-worker
```

Mantenha /etc/hnsp/hnsp.env, PRINT_ENABLED=true, PRINT_QUEUE=informatica e PRINT_LP_PATH=/usr/bin/lp como já configurados. Não recadastre a impressora. O pacote não contém a configuração real do servidor e não troca esse arquivo. Não precisa instalar LibreOffice no servidor: o PDF base já acompanha os fontes.

## 3. Conferir no navegador

Use Ctrl+F5. Entre com colaborador e com TI: abra uma nova reserva e confira o Ramal ao lado do equipamento. Faça uma reserva, revise e confirme; o ramal precisa estar salvo.

Nos cards, confira: uma reserva futura mantém Disponível; uma reserva no período atual fica Pronto para retirada; registrar retirada muda para Em uso e mostra previsão; registrar devolução libera o equipamento ou mostra o próximo compromisso/manutenção/preparação. Atrasos continuam em uso até a devolução física. Não aparecem dados privados de outra pessoa nos cards.

Se uma tela ainda estiver antiga, confirme que o pacote foi extraído no /opt/hnsp correto, que collectstatic terminou e que ambos os serviços foram reiniciados. Reiniciar sozinho não atualiza templates ou fontes.

## Recuar

Pare os serviços, restaure os fontes do backup, execute collectstatic novamente e reinicie. Não restaure o banco por cima de novas reservas; esta funcionalidade não exige desfazer migrações nem apagar histórico.
