"""Remove somente caches Python e pacotes antigos conhecidos; simula por padrao.

Nao acessa banco, configuracao, uploads, dependencias ou servicos.
"""
import argparse
import os
from pathlib import Path


OLD_PACKAGES = (
    'hnsp-aba-update', 'hnsp-agenda-retirada-update', 'hnsp-agendamento-local-update',
    'hnsp-calendario-continuo-update', 'hnsp-chat-ti-update', 'hnsp-devolucao-agenda-update',
    'hnsp-equipe-ti-update', 'hnsp-horarios-update', 'hnsp-imediato-escuro-update',
    'hnsp-layout-slack-update', 'hnsp-layout-update', 'hnsp-ldap-389-update',
    'hnsp-perfil-banner-digitacao-update', 'hnsp-perfil-foto-update', 'hnsp-perfil-ti-update',
    'hnsp-presenca-rapida-update', 'hnsp-simbolo-update', 'hnsp-slack-devolucao-update',
    'hnsp-teste-slack-update',
)


def safe_file(path, boundary):
    """Recusa links e qualquer caminho que escape do diretorio examinado."""
    boundary = boundary.absolute()
    path = path.absolute()
    if boundary.is_symlink() or not path.is_relative_to(boundary):
        return False
    if any(part.is_symlink() for part in (path, *path.parents) if part.is_relative_to(boundary)):
        return False
    return path.is_file() and path.resolve().is_relative_to(boundary.resolve())


def candidates(root, temporary=None):
    root = Path(root).absolute()
    if root.is_symlink() or not (root / 'manage.py').is_file() or not (root / 'config/settings.py').is_file():
        raise ValueError('Diretorio nao reconhecido como projeto HNSP.')
    found = []
    for folder in ('config', 'core', 'scripts', 'tests'):
        base = root / folder
        if base.is_symlink():
            continue
        for directory, dirs, files in os.walk(base, followlinks=False):
            dirs[:] = [name for name in dirs if not (Path(directory) / name).is_symlink()]
            if Path(directory).name != '__pycache__':
                continue
            for name in files:
                path = Path(directory) / name
                if path.suffix in ('.pyc', '.pyo') and safe_file(path, root):
                    found.append(path)
    locations = [root / 'dist']
    if temporary is not None:
        temporary = Path(temporary)
        if temporary != Path('/tmp') or root != Path('/opt/hnsp'):
            raise ValueError('Limpeza temporaria permitida somente em /tmp com projeto /opt/hnsp.')
        locations.append(temporary)
    for folder in locations:
        if folder.is_symlink():
            continue
        for stem in OLD_PACKAGES:
            for suffix in ('.tar.gz', '.tar.gz.sha256'):
                path = folder / (stem + suffix)
                if safe_file(path, folder):
                    found.append(path)
    return sorted(set(found))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Excluir os arquivos listados.')
    parser.add_argument('--server-temp', action='store_true', help='Incluir pacotes antigos conhecidos em /tmp do servidor.')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    paths = candidates(root, Path('/tmp') if args.server_temp else None)
    size = sum(path.stat().st_size for path in paths)
    for path in paths:
        print(path)
    print(f'{len(paths)} arquivos; {size / 1024 / 1024:.2f} MiB; modo: {"EXCLUIR" if args.apply else "SIMULACAO"}.')
    if args.apply:
        for path in paths:
            path.unlink()
        print('Limpeza concluida. Nao e necessario reiniciar os servicos.')


if __name__ == '__main__':
    main()
