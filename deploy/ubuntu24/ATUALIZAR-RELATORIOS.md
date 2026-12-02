# Relatorios de reservas e equipe na lateral

A aba Relatorios fica no menu administrativo e e exclusiva de contas da TI. O backend bloqueia usuarios comuns tanto na consulta quanto no download.

- Filtros por periodo de retirada prevista, equipamento (incluindo historico de equipamentos desativados), status, responsavel e departamento.
- Pesquisa por nome do equipamento, patrimonio ou numero da reserva.
- Periodo inicial: primeiro dia do mes ate hoje. As datas inicial e final sao inclusivas no fuso America/Sao_Paulo. Reservas cuja retirada prevista ocorreu antes do periodo nao entram, mesmo que a devolucao esteja dentro dele.
- Indicadores: total, concluidas, em uso e em atraso agora. Resumo por equipamento e listagem com 25 reservas por pagina.
- Baixar CSV exporta todas as reservas filtradas, independentemente da pagina aberta. O arquivo usa UTF-8, separador ponto e virgula e horarios de Brasilia. Inclui finalidade, local de utilizacao e horarios efetivos quando registrados. Textos sao protegidos contra interpretacao como formulas de planilha.
- O patrimonio permanece texto no arquivo. Ao importar no Excel, defina a coluna Patrimonio como Texto para preservar os zeros a esquerda, por exemplo 000004. A abertura direta de CSV pode aplicar conversoes automaticas do Excel.

A equipe da TI permanece em lista vertical na barra lateral, acima do perfil. O controle de tema foi movido para o topo, compacto e ao lado de Sair, nos dois perfis. A navegacao possui rolagem independente. Presenca, fotos e pop-ups continuam funcionando. Nao ha criacao automatica de usuarios ou alteracao de permissoes.

O pacote e cumulativo e inclui as alteracoes anteriores de login, formulario, temas, animacoes e rodape. Nao ha nova dependencia ou migracao especifica de relatorios. Nenhum envio real e feito pela geracao do relatorio. O servidor nao foi atualizado automaticamente.

## Windows - PowerShell

```powershell
scp "PROJECT_DIR\dist\hnsp-relatorios-update.tar.gz" "PROJECT_DIR\dist\hnsp-relatorios-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Servidor - PuTTY

Confira o checksum. Continue somente depois de OK:

```bash
cd /tmp
sha256sum -c hnsp-relatorios-update.tar.gz.sha256
```

Execute um comando por vez e pare se houver erro. /opt/hnsp continua apontando para /dados/hnsp/app. O banco continua usando o socket Unix na porta 5433.

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o postgres -g postgres -m 0700 /dados/hnsp/backups
sudo -u postgres pg_dump -h /var/run/postgresql -p 5433 -Fc -f /dados/hnsp/backups/antes-relatorios-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /dados/hnsp/backups/fontes
sudo tar -czf /dados/hnsp/backups/fontes/antes-relatorios-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-relatorios-update.tar.gz --strip-components=1 -C /opt/hnsp
sudo rm -f -- /opt/hnsp/core/team_chat.py /opt/hnsp/static/team-chat.js /opt/hnsp/static/team-chat.css /opt/hnsp/templates/includes/team_chat.html /opt/hnsp/tests/test_team_chat.py
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl is-active hnsp-web hnsp-worker
```

A remocao explicita acima e apenas do chat de teste ja desativado. Nenhuma reserva, mensagem historica, foto, configuracao real ou backup e apagado.

Use Ctrl+F5. Entre como TI, confira a equipe na lateral e abra Relatorios. Teste filtros e download, inclusive uma consulta com mais de 25 registros. Confirme que os totais e a exportacao abrangem todas as paginas e que dados de retirada/devolucao efetiva refletem o historico. Um usuario comum nao deve ver a aba e deve receber acesso negado ao tentar abrir /ti/relatorios/ diretamente.

Para recuar, pare os servicos, restaure config, core, templates e static do backup de fontes, execute collectstatic --clear --noinput e reinicie. Nao e necessario restaurar o banco para desfazer esta funcionalidade de consulta. Mantenha o backup do banco protegido e avalie dados novos antes de qualquer restauracao integral.
