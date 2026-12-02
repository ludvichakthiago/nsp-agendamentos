# Retirada no minuto atual e modo escuro do painel TI

Com `MIN_NOTICE_MINUTES=0`, o horário mínimo passa a ser o início do minuto atual, conforme a precisão dos campos da interface. Exemplo: às 17:39:45 é permitido escolher 17:39; 17:38 continua bloqueado. A devolução deve ser posterior à retirada e estar no futuro. Antecedência maior que zero continua sendo respeitada integralmente.

A confirmação revalida o relógio: se o minuto selecionado se tornar anterior ao minuto atual antes de confirmar, escolha novamente. A alteração não registra retirada física automaticamente nem libera empréstimos abertos. Sobreposição e manutenção continuam bloqueando reservas.

O painel administrativo tinha fundo branco literal nos cartões de indicadores. Agora usa a superfície do tema, com cor de texto e borda adequadas no modo escuro.

## Aplicar no servidor existente

Transfira `hnsp-imediato-escuro-update.tar.gz` e `.sha256` para `/tmp`.

```bash
cd /tmp
sha256sum -c hnsp-imediato-escuro-update.tar.gz.sha256
```

Após `OK`, faça uma cópia dos arquivos alterados:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo cp -n /opt/hnsp/core/services.py /opt/hnsp/core/services.py.pre-imediato
sudo cp -n /opt/hnsp/core/forms.py /opt/hnsp/core/forms.py.pre-imediato
sudo cp -n /opt/hnsp/core/views.py /opt/hnsp/core/views.py.pre-imediato
sudo cp -n /opt/hnsp/static/app.css /opt/hnsp/static/app.css.pre-imediato
sudo cp -n /opt/hnsp/static/dark.css /opt/hnsp/static/dark.css.pre-imediato
sudo tar -xzf /tmp/hnsp-imediato-escuro-update.tar.gz -C /opt
cd /opt/hnsp
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py check
```

Se `check` terminar sem erros, publique os estáticos e inicie:

```bash
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py collectstatic --noinput
sudo systemctl start hnsp-web hnsp-worker
```

Se algum comando falhar, pare nessa etapa para diagnóstico. Não há migrações, alterações de banco, credenciais, LDAP ou novas dependências neste pacote. A configuração externa permanece preservada. Recarregue o navegador com Ctrl+F5 e teste o minuto atual e o painel administrativo escuro.
