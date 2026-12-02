# Símbolo HNSP no canto superior esquerdo

A navegação do colaborador e da TI mostra somente o símbolo fornecido, sem o nome por extenso e sem a legenda. O arquivo já contém transparência real; ele foi copiado sem alterações, preservando as cores. O preto do visualizador não faz parte dos pixels visíveis da imagem. A tela de entrada continua usando a logo completa.

No PowerShell do Windows, transfira:

```powershell
scp "PROJECT_DIR\dist\hnsp-simbolo-update.tar.gz" "PROJECT_DIR\dist\hnsp-simbolo-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

No PuTTY:

```bash
cd /tmp
sha256sum -c hnsp-simbolo-update.tar.gz.sha256
```

Somente após `OK`, execute um comando por vez e pare se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-simbolo-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp templates/base.html templates/includes/brand.html static/hnsp.css
sudo tar -xzf /tmp/hnsp-simbolo-update.tar.gz -C /opt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo reiniciar-hnsp
```

Depois, Ctrl+F5 no navegador. Não há alteração de banco, credenciais, reservas ou dependências. A limpeza de estáticos recompõe apenas o diretório publicado, para evitar resíduos de pacotes anteriores.
