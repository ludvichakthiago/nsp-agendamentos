#!/usr/bin/env bash
# Apenas reinicia os servicos; nao atualiza codigo, estaticos ou banco.
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    printf '%s\n' 'Execute com sudo: sudo reiniciar-hnsp'
    exit 1
fi

printf '%s\n' 'Reiniciando a aplicacao HNSP...'
systemctl restart hnsp-web.service hnsp-worker.service

for service in hnsp-web.service hnsp-worker.service; do
    if ! systemctl is-active --quiet "$service"; then
        printf 'Falha: %s nao esta ativo.\n' "$service" >&2
        systemctl status "$service" --no-pager || true
        exit 1
    fi
done

printf '%s\n' 'Web e worker estao ativos.'
systemctl status hnsp-web.service hnsp-worker.service --no-pager
