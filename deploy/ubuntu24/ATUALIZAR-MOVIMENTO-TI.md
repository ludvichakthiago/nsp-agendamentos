# Movimento suave: login compartilhado e telas da TI

O login compartilhado recebe entrada suave do formulario e feedback visual no envio. As telas autenticadas da TI recebem entrada discreta de titulos, paineis e cards, feedback dos controles, expansao das observacoes, atualizacao visual do calendario quando o usuario troca o periodo e abertura/fechamento do chat, do perfil da equipe e do recorte de imagem.

O painel do colaborador nao carrega `motion.css` nem `motion.js`. Nao ha atraso artificial antes de navegar, autenticar ou enviar formularios. As animacoes respeitam `prefers-reduced-motion`; sem suporte a Web Animations, os componentes continuam funcionando sem os efeitos. Nao ha nova dependencia nem migracao especifica desta mudanca. Os dados e as regras de acesso permanecem os mesmos.

O pacote e cumulativo dos fontes de runtime, incluindo os quatro indicadores iniciais e o controle Ver mais / Ver menos. A publicacao no servidor ainda deve ser feita manualmente. Nenhuma mensagem real foi enviada durante os testes locais.

## Windows - PowerShell

```powershell
scp "PROJECT_DIR\dist\hnsp-movimento-ti-update.tar.gz" "PROJECT_DIR\dist\hnsp-movimento-ti-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Servidor - PuTTY

Confira o pacote; continue somente depois de OK:

```bash
cd /tmp
sha256sum -c hnsp-movimento-ti-update.tar.gz.sha256
```

Execute um comando por vez. Se algum falhar, pare e envie o erro. A aplicacao esta em `/dados/hnsp/app`, acessivel pelo link `/opt/hnsp`; os comandos abaixo usam esse caminho existente. Os backups ficam em `/dados`.

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o postgres -g postgres -m 0700 /dados/hnsp/backups
sudo -u postgres pg_dump -h /var/run/postgresql -p 5433 -Fc -f /dados/hnsp/backups/antes-movimento-ti-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /dados/hnsp/backups/fontes
sudo tar -czf /dados/hnsp/backups/fontes/antes-movimento-ti-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-movimento-ti-update.tar.gz --strip-components=1 -C /opt/hnsp
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl is-active hnsp-web hnsp-worker
```

Use Ctrl+F5. Valide entrada compartilhada, painel da TI (Ver mais / Ver menos), calendario, observacoes opcionais, perfil, pop-up da equipe, chat e recorte. Verifique teclado e temas claro/escuro. Ative a opcao de reduzir movimento do sistema para conferir a versao sem efeitos. Entre como colaborador para confirmar que seu painel continua sem a nova camada de animacao.

Para recuar a apresentacao, pare os servicos e restaure `templates` e `static` do backup de fontes. Depois execute collectstatic com --clear e reinicie. A inclusao de arquivos novos `motion.css` e `motion.js` nao obriga apagar nada: os templates anteriores deixam de referencia-los. Nao restaure o banco apenas para desfazer efeitos visuais.
