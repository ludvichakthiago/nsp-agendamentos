# Perfil exclusivo da TI

O nome no rodapé da navegação abre `/ti/perfil/` somente para administradores da TI. Exibe os dados da própria conta, sem edição local de dados ou permissões do AD. Colaboradores recebem acesso negado mesmo usando a URL diretamente. Não há migração nem novas dependências.

No PowerShell do Windows:

```powershell
scp "PROJECT_DIR\dist\hnsp-perfil-ti-update.tar.gz" "PROJECT_DIR\dist\hnsp-perfil-ti-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

No PuTTY:

```bash
cd /tmp
sha256sum -c hnsp-perfil-ti-update.tar.gz.sha256
```

Depois de `OK`, execute um comando por vez e pare se houver erro:

```bash
sudo systemctl stop hnsp-web
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-perfil-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp config/urls.py core/views.py templates/base.html static/hnsp.css
sudo tar -xzf /tmp/hnsp-perfil-ti-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web
```

Atualize com Ctrl+F5 e clique no seu nome no canto inferior. Teste também com uma conta comum: ela não deve ter link nem acesso à página.
