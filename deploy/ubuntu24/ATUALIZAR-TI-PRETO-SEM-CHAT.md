# Tema preto da TI e remocao do chat

Tema da TI com preto e grafite neutros nas superficies, barra lateral, cards, formularios e calendario. Azul e cores da logo ficam nos destaques, botoes e indicadores. A preferencia da TI usa a chave local hnsp.theme.ti, separada da preferencia do colaborador. O padrao inicial da TI e escuro; o botao da lateral continua alternando claro/escuro. As animacoes ja aprovadas agora tambem estao no painel e nas telas do colaborador, incluindo equipamentos, reservas, calendario e observacoes expansiveis. O tema do colaborador permanece o anterior.

Chat removido da interface, das rotas e do codigo de runtime. A URL /ti/chat/ retorna 404; nao ha mais consultas periodicas ou envio de mensagens pelo chat. A presenca da equipe, fotos, banners e perfis continuam funcionando. As tabelas e migracoes historicas do chat sao mantidas para nao apagar mensagens antigas nem quebrar bancos existentes. Nao ha migracao nova e nao e necessario alterar o arquivo real /etc/hnsp/hnsp.env. Um TI_CHAT_USERS antigo nesse arquivo e ignorado.

O pacote e cumulativo e inclui a expansao Ver mais / Ver menos e as animacoes da TI. Nao usar o pacote antigo de chat para atualizar esta versao.

Os itens de navegacao da barra lateral, tanto na TI quanto no colaborador, aumentam 2,5% no hover e 1% enquanto pressionados, com origem central e transicao de 180 ms ease. O efeito usa transform, sem deslocar os outros itens, e reserva espaco interno para nao recortar as bordas. Fica desativado em ponteiros de toque e com movimento reduzido.

O rodape colorido do Sistemas NSP foi incorporado ao Agendamentos. A faixa fica fixa na borda inferior da janela, de ponta a ponta. O login so rola quando o conteudo nao cabe na janela. A faixa aparece somente na tela de login, nos dois temas.

Textos do login simplificados: NSP EQUIPAMENTOS e a orientacao para usar o login e senha do computador. Removidos Portal interno, Reserva de equipamentos, Equipamentos compartilhados / Rotina organizada e o aviso abaixo do botao Entrar. Autenticacao e modo demonstrativo mantidos.

Inicio do colaborador: titulo EQUIPAMENTOS NSP e clique no card ativo corrigido, com link proprio sobre imagem e texto. O formulario recebe o equipamento selecionado; Agenda continua abrindo o calendario. Equipamentos indisponiveis nao recebem o link de reserva.

Agendamento com quatro campos separados: Data da retirada, Horario da retirada, Data da devolucao e Horario da devolucao. Funciona na criacao e edicao, inclusive para a TI. O calendario continua preenchendo a data selecionada. Revisao, confirmacao e regras de conflito mantidas no servidor, com fuso America/Sao_Paulo. Nao ha migracao nova. Formularios antigos ja abertos continuam aceitos durante a atualizacao.

Formulario simplificado: NSP Agendamento, titulos Data e Hora da Retirada / Data e Hora da Devolucao, com duas caixas em cada grupo. Rotulos individuais continuam acessiveis aos leitores de tela. Removidos avisos de antecedencia e fuso da interface; validacoes permanecem no servidor. Orientacao de retirada/devolucao com a equipe de TI recebe destaque discreto.

Cabecalho NSP Agendamentos nos dois perfis. Os cards de equipamentos recebem bordas superiores nas cores turquesa, amarelo, coral e azul-claro, preservadas tambem no modo escuro.

## Windows - PowerShell

```powershell
scp "PROJECT_DIR\dist\hnsp-ti-preto-sem-chat-update.tar.gz" "PROJECT_DIR\dist\hnsp-ti-preto-sem-chat-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Servidor - PuTTY

Confira o pacote; continue somente depois de OK:

```bash
cd /tmp
sha256sum -c hnsp-ti-preto-sem-chat-update.tar.gz.sha256
```

Execute um comando por vez. Se algum falhar, pare e envie o erro. A aplicacao esta em `/dados/hnsp/app`, acessivel pelo link `/opt/hnsp`; os comandos abaixo usam esse caminho existente. Os backups ficam em `/dados`.

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o postgres -g postgres -m 0700 /dados/hnsp/backups
sudo -u postgres pg_dump -h /var/run/postgresql -p 5433 -Fc -f /dados/hnsp/backups/antes-ti-preto-sem-chat-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /dados/hnsp/backups/fontes
sudo tar -czf /dados/hnsp/backups/fontes/antes-ti-preto-sem-chat-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-ti-preto-sem-chat-update.tar.gz --strip-components=1 -C /opt/hnsp
sudo rm -f -- /opt/hnsp/core/team_chat.py /opt/hnsp/static/team-chat.js /opt/hnsp/static/team-chat.css /opt/hnsp/templates/includes/team_chat.html /opt/hnsp/tests/test_team_chat.py
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl is-active hnsp-web hnsp-worker
```

Use Ctrl+F5. Entre como TI e confira fundo preto, cards, calendario, formularios, perfil, presenca e alternancia claro/escuro. A opcao escolhida na TI nao deve alterar a preferencia do colaborador. O botao flutuante de chat nao deve aparecer. Um acesso manual a /ti/chat/ deve responder com pagina nao encontrada.

O comando rm lista somente os cinco arquivos obsoletos do chat. collectstatic --clear recompõe a pasta gerada e remove as copias estaticas antigas. Os backups de fontes mantem a versao anterior. O historico do chat, reservas e perfis no banco nao sao excluidos.

Para recuar, pare os servicos e restaure config, core, templates e static do backup de fontes. Execute collectstatic com --clear e reinicie. Nao e necessario restaurar o banco para desfazer o tema ou recuperar a interface anterior do chat. Nao remova migracoes ou tabelas de chat manualmente.
