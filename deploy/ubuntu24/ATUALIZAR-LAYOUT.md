# Alinhamento das datas e indicadores no modo escuro

O texto de orientação da retirada fica abaixo do campo, alinhando as duas datas. Os indicadores da TI têm fundo escuro e cores de texto explícitas; bordas de destaque da identidade HNSP permanecem visíveis.

Transfira `hnsp-layout-update.tar.gz` e `.sha256` para `/tmp` no Ubuntu. No PuTTY, execute um comando por vez e pare se houver erro:

```bash
cd /tmp
sha256sum -c hnsp-layout-update.tar.gz.sha256
```

Somente após `OK`:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-layout-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp templates/reservation_form.html static/app.css static/dark.css
sudo tar -xzf /tmp/hnsp-layout-update.tar.gz -C /opt
cd /opt/hnsp
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py collectstatic --clear --noinput
sudo install -m 0755 /opt/hnsp/deploy/ubuntu24/reiniciar-hnsp.sh /usr/local/bin/reiniciar-hnsp
sudo reiniciar-hnsp
```

`collectstatic` é necessário para publicar os estilos. Após reiniciar, abra novamente a página e pressione Ctrl+F5. Reiniciar sem publicar os estáticos pode deixar o visual antigo. Não há migração ou alteração de banco, AD ou configuração externa nesta atualização.

`--clear` recompõe o diretório gerado `staticfiles` para recuperar instalações que receberam os pacotes antigos com data de modificação zerada. Não apaga os fontes de `static`, reservas ou configuração. Os pacotes atuais preservam a data de modificação dos arquivos.
