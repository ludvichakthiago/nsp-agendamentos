"""Cria configuracao local exclusiva; nunca sobrescreve nem imprime segredos."""
import argparse
import ipaddress
import os
from pathlib import Path
import secrets


def main():
    parser = argparse.ArgumentParser(description='Prepara a configuracao HNSP para Ubuntu/HTTP:8082.')
    parser.add_argument('--ip', type=ipaddress.IPv4Address, required=True, help='IPv4 real do servidor.')
    parser.add_argument('--output', type=Path, default=Path('/etc/hnsp/hnsp.env'))
    args = parser.parse_args()
    template = Path(__file__).resolve().parent.parent / 'deploy/ubuntu24/hnsp.env.example'
    content = template.read_text(encoding='utf-8').replace('IP_DO_SERVIDOR', str(args.ip))
    content = content.replace('SECRET_KEY=\n', f'SECRET_KEY={secrets.token_urlsafe(64)}\n')
    # O_EXCL impede substituir configuracao ou seguir um link para arquivo existente.
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
        stream.write(content)
    print(f'Configuracao criada em {args.output}. Preencha o AD no proprio servidor.')
    print('HTTP nao criptografa o acesso do navegador. Nenhum envio externo foi habilitado.')


if __name__ == '__main__':
    main()
