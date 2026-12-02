# Agendamento direto e local de utilização

Atualização cumulativa dos fontes da aplicação: inclui o campo de local de utilização, cartões clicáveis, formulário compacto e as melhorias já entregues de perfil, equipe, chat e devolução. Preserve o arquivo real `/etc/hnsp/hnsp.env`; o pacote não contém banco ou segredos.

## Funcionamento

- Na tela inicial, clicar na imagem, no nome ou no corpo de um cartão ativo abre **Nova reserva** com o equipamento selecionado. O link **Agenda** continua abrindo a disponibilidade. Equipamentos indisponíveis não ganham o link de agendamento e a confirmação mantém as verificações do servidor.
- Finalidade e **Local de utilização** têm caixas do mesmo tamanho reduzido, lado a lado em desktop. No celular ficam empilhadas para preservar legibilidade.
- Local é obrigatório no formulário de criação, resumo e edição, com até 500 caracteres. Fica salvo na reserva e na auditoria e aparece nos detalhes permitidos ao responsável e à TI.
- Reservas anteriores ficam com local vazio e exibem **Não informado**; nenhum local foi inventado. Ao editar pelo formulário, informe o local. Rotinas internas anteriores continuam compatíveis quando não passam o novo argumento; a interface web exige o preenchimento no backend.
- O local de utilização não é o local de retirada do equipamento: os dois permanecem separados. O novo campo não foi acrescentado às notificações externas nem ao calendário de terceiros.
- Espaçamentos, título e campos foram compactados para manter o botão **Conferir reserva** visível em desktop. O rodapé repetido é ocultado somente nesta tela; o aviso de horário e retirada/devolução permanece. Em telas pequenas, zoom elevado, erros de validação ou campos opcionais expandidos pode haver rolagem, sem esconder campos ou cortar conteúdo.

## Transferência — PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-agendamento-local-update.tar.gz" "PROJECT_DIR\dist\hnsp-agendamento-local-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Instalação — PuTTY

```bash
cd /tmp
sha256sum -c hnsp-agendamento-local-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez e pare se houver erro:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-agendamento-local-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-agendamento-local-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config core templates static
sudo tar -xzf /tmp/hnsp-agendamento-local-update.tar.gz -C /opt
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl status hnsp-web hnsp-worker --no-pager
```

Existe migração **0009**. O Django aplica somente as migrações pendentes incluídas no pacote. Não muda banco/LDAP/Slack nas variáveis de ambiente, nem a configuração ativa do Nginx. Se ainda estiver pendente o limite de upload do banner, siga o guia específico dessa melhoria; não é necessário para o campo de local.

Após Ctrl+F5, entre como colaborador, clique na imagem do equipamento e confira a seleção. Preencha finalidade e local, confira o resumo, confirme e verifique os detalhes. Edite o local e confirme a atualização. Confira também o link Agenda e a recusa de períodos ocupados. Não envie credenciais ou dados reais para testar.

## Recuperação

Para recuar o código, pare os serviços, restaure o backup de fontes e publique os estáticos antes de reiniciar. O campo novo pode permanecer no banco: possui padrão vazio no próprio banco para compatibilidade com o código anterior. Reverter a migração exclui o local salvo; não é necessário para recuar o código. Considere as reservas posteriores ao backup antes de restaurar integralmente o banco.
