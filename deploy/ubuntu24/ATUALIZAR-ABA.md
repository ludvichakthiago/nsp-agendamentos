# Ícone e título da aba

A aba usa o símbolo transparente HNSP e o título `NSP · Agendamentos`. A tela de login mantém o título `Entrar · NSP` e recebe o mesmo ícone.

No PowerShell do Windows:

```powershell
scp "PROJECT_DIR\dist\hnsp-aba-update.tar.gz" "PROJECT_DIR\dist\hnsp-aba-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

No PuTTY, confira o checksum:

```bash
cd /tmp
sha256sum -c hnsp-aba-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez e pare se houver erro:

```bash
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-aba-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp templates static/images/brand-symbol.svg
sudo tar -xzf /tmp/hnsp-aba-update.tar.gz --strip-components=1 -C /opt/hnsp
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web
```

Atualize com Ctrl+F5. Se o navegador mantiver o ícone antigo, feche a aba e abra o site novamente. Não altera banco, LDAP ou notificações.
