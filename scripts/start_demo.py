"""Inicializa a demonstração local sem depender de scripts PowerShell."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description='Inicia a demonstração local, sem envio de mensagens reais.')
    parser.add_argument('--port', type=int, default=8000, help='Porta local (padrão: 8000).')
    parser.add_argument('--prepare-only', action='store_true', help='Prepara o banco e os estáticos sem iniciar o servidor.')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Escolha uma porta entre 1024 e 65535.')

    project_dir = Path(__file__).resolve().parent.parent
    os.chdir(project_dir)
    sys.path.insert(0, str(project_dir))
    # Valores explícitos prevalecem sobre .env e impedem envio externo.
    os.environ.update(APP_ENV='development', AUTH_MODE='demo', DATABASE_ENGINE='sqlite',
                      ALLOW_EXTERNAL_SEND='false', EMAIL_ENABLED='true', SLACK_ENABLED='true',
                      APP_URL=f'http://127.0.0.1:{args.port}', ALLOWED_HOSTS='localhost,127.0.0.1',
                      DJANGO_SETTINGS_MODULE='config.settings')
    for command in (['migrate', '--noinput'], ['demo'], ['collectstatic', '--noinput']):
        subprocess.run([sys.executable, str(project_dir / 'manage.py'), *command], check=True)
    if args.prepare_only:
        return

    from config.wsgi import application
    from waitress import serve
    print(f'\nDemonstração: http://127.0.0.1:{args.port}', flush=True)
    print('Contas fictícias. Envio externo desabilitado. Para encerrar, pressione Ctrl+C.', flush=True)
    serve(application, host='127.0.0.1', port=args.port, threads=4)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nDemonstração encerrada. Os dados locais foram preservados.')
    except subprocess.CalledProcessError as error:
        print('A preparação falhou. Confira a mensagem acima antes de tentar novamente.', file=sys.stderr)
        sys.exit(error.returncode)
