# Painel da TI: quatro indicadores principais

Visiveis inicialmente, nesta ordem: Reservas de hoje, Equipamentos em uso, Disponiveis fisicamente agora e Retiradas previstas hoje. O controle Ver mais revela devolucoes previstas, manutencao, atrasos e falhas de notificacao. Ao expandir, o texto muda para Ver menos. A secao inicia recolhida e expande suavemente em uma segunda linha alinhada aos indicadores principais. O botao fica abaixo e acompanha a expansao. Funciona por teclado e respeita a preferencia de movimento reduzido. Sem JavaScript, os oito indicadores ficam visiveis. A tela do colaborador permanece igual.

Inclui correcao da indentacao invalida no inicio de core/notifications.py. Nao ha mudanca no envio de mensagens.

## PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-painel-indicadores-update.tar.gz" "PROJECT_DIR\dist\hnsp-painel-indicadores-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## PuTTY

Pacote cumulativo dos fontes da aplicação. Não há migração nova específica desta mudança, nem alteração de segredos ou do Nginx. Migrações anteriores pendentes serão aplicadas pelo Django.

```bash
cd /tmp
sha256sum -c hnsp-painel-indicadores-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez e pare se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-indicadores-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-indicadores-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-painel-indicadores-update.tar.gz --strip-components=1 -C /opt/hnsp
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py reconcile_agenda
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
```

Use Ctrl+F5. Entre como TI, confira os quatro indicadores e alterne Ver mais / Ver menos. Verifique tambem o tema escuro e o acesso pelo teclado.

Para recuar, pare os serviços, restaure os fontes salvos, publique novamente os estáticos e reinicie. A correção de bloqueios terminais antigos feita por `reconcile_agenda` não deve ser desfeita em lote: podem existir novas reservas nos períodos liberados. Considere dados posteriores antes de restaurar um backup integral do banco.
