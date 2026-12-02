# Melhoria de horários de reserva e diagnóstico do relógio

A tela anterior aceitava somente minutos, mas validava contra o horário do servidor incluindo segundos. Escolher 16:42 às 16:42:30 significa um instante passado, embora pareça ser o horário atual. Isso é uma possibilidade; sem conferir o relógio e a antecedência efetivos da aplicação, não é possível concluir a causa de uma captura isolada.

Esta atualização mostra o primeiro minuto permitido no campo de retirada e informa o horário do servidor com segundos em caso de recusa. Na revisão atual, com antecedência zero, aceita-se o minuto corrente; minutos anteriores são recusados. Antecedência maior que zero permanece integralmente exigida. A confirmação continua revalidando: se o horário passar enquanto o resumo estiver aberto, é necessário escolher outro horário futuro. O modo administrativo de ajuste de empréstimo em uso mantém a retirada original.

## Aplicar

Transfira `hnsp-horarios-update.tar.gz` e o arquivo `.sha256` para `/tmp` no Ubuntu. No PuTTY:

```bash
cd /tmp
sha256sum -c hnsp-horarios-update.tar.gz.sha256
```

Prossiga somente com `OK`. Faça uma cópia dos três arquivos substituídos e aplique a atualização:

```bash
sudo systemctl stop hnsp-web hnsp-worker
sudo cp -n /opt/hnsp/core/services.py /opt/hnsp/core/services.py.pre-horarios
sudo cp -n /opt/hnsp/core/forms.py /opt/hnsp/core/forms.py.pre-horarios
sudo cp -n /opt/hnsp/core/views.py /opt/hnsp/core/views.py.pre-horarios
sudo tar -xzf /tmp/hnsp-horarios-update.tar.gz -C /opt
cd /opt/hnsp
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py check
sudo systemctl start hnsp-web hnsp-worker
```

Se `check` falhar, não prossiga com a inicialização; preserve a mensagem de erro para diagnóstico. Esta atualização não altera banco, LDAP, configuração externa ou dependências, e não precisa de migrações nem collectstatic. Recarregue o formulário no navegador depois de reiniciar o serviço.

## Diagnóstico sem credenciais

Após aplicar, execute no PuTTY, a partir de `/opt/hnsp`:

```bash
sudo -u hnsp env HNSP_ENV_FILE=/etc/hnsp/hnsp.env /opt/hnsp/.venv/bin/python manage.py check_clock
```

O comando mostra somente UTC, fuso, horário local, antecedência e primeiro minuto permitido. Não acessa o AD, não grava reservas e não imprime configuração com segredos.

Para avaliar uma retirada específica, acrescente, por exemplo, `--pickup 2026-11-03T16:42`. O resultado vale para o instante em que o diagnóstico foi executado, não comprova o horário do momento de uma captura anterior.

Ubuntu em UTC não é um problema: `19:41 UTC` corresponde a `16:41` em São Paulo. A aplicação deve exibir `America/Sao_Paulo`. Se o relógio físico estiver incorreto, confirme sincronização com `timedatectl status` antes de alterar qualquer configuração de NTP; não compense o problema desabilitando a validação de reservas.
