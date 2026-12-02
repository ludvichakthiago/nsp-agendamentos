# Limpeza dos arquivos gerados

A revisão local encontrou referências para todos os templates e assets. Arquivos de inicialização, migrações e comandos são carregados pelo Django e não podem ser classificados como inúteis apenas pela ausência de um import explícito. Nenhum fonte foi removido.

Foram removidos localmente 203 arquivos, aproximadamente 44,96 MiB:

- 38 pacotes antigos e respectivos checksums; os dois pacotes atuais foram mantidos.
- Caches Python da aplicação e cache do pytest.
- Saídas temporárias das execuções de testes em `.tools/pytest-*`.
- Duas imagens usadas no teste de recorte, uma prévia JSON de mensagem, dois logs de teste e o arquivo compactado de download do PostgreSQL, já extraído.

Mantidos: `.venv`, fontes, dependências, migrações, testes, documentação e suas evidências, arquivos de instalação, `staticfiles`, banco demonstrativo, binários e cluster local de PostgreSQL usados nos testes de concorrência. O banco de produção e as fotos/banners nele armazenados não foram acessados. Configurações, backups e uploads não fazem parte da limpeza.

Validação anterior à exclusão: 231 testes passaram e 5 testes específicos de PostgreSQL foram pulados nesta execução. Sintaxe JavaScript e módulos Python verificados. A limpeza não muda o comportamento do site.

## Servidor 192.0.2.40

A limpeza remota ainda precisa ser executada no PuTTY. Não é necessário atualizar a aplicação nem reiniciar os serviços para remover esses resíduos.

O script usa uma lista fechada de nomes de pacotes antigos, mantém `hnsp-ubuntu24-8082.tar.gz` e `hnsp-reserva-por-dia-update.tar.gz`, e remove somente caches `.pyc`/`.pyo` em `__pycache__` de `config`, `core`, `scripts` e `tests`. Não segue links simbólicos. Arquivos desconhecidos permanecem intactos. A pasta `/tmp` inteira nunca é apagada.

No **PowerShell do Windows**, envie o script:

```powershell
scp "PROJECT_DIR\scripts\clean_generated.py" ti@192.0.2.40:/tmp/hnsp-clean-generated.py
```

No **PuTTY**, instale e veja a simulação:

```bash
sudo install -o root -g root -m 0644 /tmp/hnsp-clean-generated.py /opt/hnsp/scripts/clean_generated.py
sudo /opt/hnsp/.venv/bin/python /opt/hnsp/scripts/clean_generated.py --server-temp
```

Execute a limpeza dos arquivos listados:

```bash
sudo /opt/hnsp/.venv/bin/python /opt/hnsp/scripts/clean_generated.py --server-temp --apply
```

O resumo informa a quantidade e o tamanho realmente removidos nesse servidor. Nenhum acesso ao AD, Slack, SMTP ou banco é feito pelo script. Executá-lo novamente é permitido; arquivos que já desapareceram não entram na nova lista. Ele não limpa backups, logs operacionais, documentos antigos ou diretórios de outros sistemas.

Depois que tiver funcionado, a cópia de transferência pode ser removida:

```bash
rm -- /tmp/hnsp-clean-generated.py
```
