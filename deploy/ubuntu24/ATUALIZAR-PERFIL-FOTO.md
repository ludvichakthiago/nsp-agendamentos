# Perfil com foto, nome de exibição e nova navegação

Esta atualização inclui migração **0004**, a dependência **Pillow** para validar e converter imagens, e novos estáticos. Não basta reiniciar os serviços: instale a dependência, migre o banco e publique os estáticos na ordem abaixo.

## Transferência — PowerShell do Windows

```powershell
scp "PROJECT_DIR\dist\hnsp-perfil-foto-update.tar.gz" "PROJECT_DIR\dist\hnsp-perfil-foto-update.tar.gz.sha256" ti@192.0.2.40:/tmp/
```

## Instalação — PuTTY

```bash
cd /tmp
sha256sum -c hnsp-perfil-foto-update.tar.gz.sha256
```

Após `OK`, execute um comando por vez. Pare se houver erro. O backup abaixo usa o PostgreSQL local na porta **5433**, conforme a instalação deste servidor:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo install -d -o hnsp -g hnsp -m 0700 /var/backups/hnsp-perfil
sudo -u hnsp pg_dump -h /var/run/postgresql -p 5433 -Fc -f /var/backups/hnsp-perfil/antes-perfil-$(date +%Y%m%d-%H%M%S).dump hnsp
sudo install -d -m 0700 /var/backups/hnsp-fontes
sudo tar -czf /var/backups/hnsp-fontes/antes-perfil-foto-$(date +%Y%m%d-%H%M%S).tar.gz -C /opt/hnsp requirements.txt config/urls.py core templates static/hnsp.css
sudo tar -xzf /tmp/hnsp-perfil-foto-update.tar.gz -C /opt
sudo /opt/hnsp/.venv/bin/python -m pip install -r /opt/hnsp/requirements.txt
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py migrate --noinput
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py check
sudo env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python /opt/hnsp/manage.py collectstatic --clear --noinput
sudo systemctl restart hnsp-web hnsp-worker
sudo systemctl status hnsp-web hnsp-worker --no-pager
```

O pip precisa de acesso ao repositório de pacotes. Não desative a validação TLS em caso de falha. Nenhuma variável de ambiente ou configuração do Nginx precisa mudar. Este pacote preserva a tela de teste manual e o layout mais recente do Slack, incluindo arquivos necessários para evitar dependências ausentes de atualizações intermediárias.

## Uso

Após Ctrl+F5, clique no seu nome no rodapé da lateral. Preencha **Nome de exibição**, selecione uma foto e clique em **Salvar perfil**. Deixar o nome vazio usa novamente o nome corporativo. A opção de remoção restaura a inicial no avatar.

- Exclusivo da TI, com autorização no backend, CSRF e edição somente da própria conta.
- Nome completo, login, e-mail, departamento e privilégios continuam gerenciados pelo AD. O login e a revalidação não apagam as preferências locais.
- Nome de exibição aparece na navegação, saudação e locais que usam a identificação visual da conta. Registros históricos já gravados não são reescritos.
- Fotos JPEG, PNG e WebP até **800 KB** e **12 milhões de pixels**. O conteúdo é decodificado, recortado e convertido em JPEG de 256×256, sem os metadados originais. SVG e arquivos inválidos são recusados.
- A foto convertida fica no banco, incluída no backup/restauração padrão PostgreSQL. Não há pasta pública de uploads. O endpoint de foto exige sessão de TI e retorna somente a foto da própria conta, sem cache público.
- Auditoria registra alterações de nome e se a foto mudou; não inclui a imagem.
- O botão de tema fica na lateral esquerda, imediatamente acima da divisória do usuário, para todos os usuários autenticados. A tela de login mantém seu controle de tema.
- O botão **Sair** ocupa o canto superior direito, com logout por POST e CSRF. O indicador “Acesso corporativo” foi removido desse cabeçalho.

## Recuperação

Guarde os dois backups. Se for necessário voltar ao código anterior, pare os serviços e restaure o backup de fontes. Os campos adicionados são compatíveis com o código anterior e podem ficar no banco; não é necessário apagar fotos ou reverter a migração para recuar o código. Para restaurar integralmente o banco, siga o procedimento de backup/restauração documentado e considere as reservas criadas depois do backup antes de substituir os dados.
