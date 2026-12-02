"""Empacota somente fontes permitidas, sem banco, venv ou configuracao real."""
import hashlib
from pathlib import Path
import tarfile
import io
import argparse

ROOT = Path(__file__).resolve().parent.parent
DIRECTORIES = ('config', 'core', 'templates', 'static', 'deploy', 'scripts', 'docs', 'tests')
FILES = ('manage.py', 'requirements.txt', 'requirements-dev.txt', 'pytest.ini', 'README.md',
         '.env.example', '.env.demo.example', 'Dockerfile', 'compose.yaml', '.gitignore')
TEXT_SUFFIXES = {'.py', '.md', '.html', '.css', '.js', '.txt', '.conf', '.service', '.example', '.yaml', '.ini', '.ps1', '.sh'}


def main():
    parser = argparse.ArgumentParser(description='Empacota fontes HNSP ou atualização pontual.')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--ldap-update', action='store_true')
    selection.add_argument('--time-update', action='store_true')
    selection.add_argument('--immediate-dark-update', action='store_true')
    selection.add_argument('--schedule-checkout-update', action='store_true')
    selection.add_argument('--layout-update', action='store_true')
    selection.add_argument('--logo-update', action='store_true')
    selection.add_argument('--slack-update', action='store_true')
    selection.add_argument('--tab-update', action='store_true')
    selection.add_argument('--profile-update', action='store_true')
    selection.add_argument('--slack-test-update', action='store_true')
    selection.add_argument('--slack-layout-update', action='store_true')
    selection.add_argument('--profile-photo-update', action='store_true')
    selection.add_argument('--team-update', action='store_true')
    selection.add_argument('--presence-fast-update', action='store_true')
    selection.add_argument('--profile-media-update', action='store_true')
    selection.add_argument('--return-release-update', action='store_true')
    selection.add_argument('--booking-flow-update', action='store_true')
    selection.add_argument('--calendar-layout-update', action='store_true')
    selection.add_argument('--calendar-day-update', action='store_true')
    selection.add_argument('--dashboard-update', action='store_true')
    selection.add_argument('--motion-update', action='store_true')
    selection.add_argument('--ti-dark-update', action='store_true')
    selection.add_argument('--reports-update', action='store_true')
    args = parser.parse_args()
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    archive = output / ('hnsp-ldap-389-update.tar.gz' if args.ldap_update else
                        'hnsp-relatorios-update.tar.gz' if args.reports_update else
                        'hnsp-ti-preto-sem-chat-update.tar.gz' if args.ti_dark_update else
                        'hnsp-movimento-ti-update.tar.gz' if args.motion_update else
                        'hnsp-painel-indicadores-update.tar.gz' if args.dashboard_update else
                        'hnsp-reserva-por-dia-update.tar.gz' if args.calendar_day_update else
                        'hnsp-calendario-continuo-update.tar.gz' if args.calendar_layout_update else
                        'hnsp-agendamento-local-update.tar.gz' if args.booking_flow_update else
                        'hnsp-devolucao-agenda-update.tar.gz' if args.return_release_update else
                        'hnsp-perfil-banner-digitacao-update.tar.gz' if args.profile_media_update else
                        'hnsp-presenca-rapida-update.tar.gz' if args.presence_fast_update else
                        'hnsp-equipe-ti-update.tar.gz' if args.team_update else
                        'hnsp-perfil-foto-update.tar.gz' if args.profile_photo_update else
                        'hnsp-layout-slack-update.tar.gz' if args.slack_layout_update else
                        'hnsp-teste-slack-update.tar.gz' if args.slack_test_update else
                        'hnsp-perfil-ti-update.tar.gz' if args.profile_update else
                        'hnsp-aba-update.tar.gz' if args.tab_update else
                        'hnsp-slack-devolucao-update.tar.gz' if args.slack_update else
                        'hnsp-simbolo-update.tar.gz' if args.logo_update else
                        'hnsp-layout-update.tar.gz' if args.layout_update else
                        'hnsp-agenda-retirada-update.tar.gz' if args.schedule_checkout_update else
                        'hnsp-imediato-escuro-update.tar.gz' if args.immediate_dark_update else
                        'hnsp-horarios-update.tar.gz' if args.time_update else 'hnsp-ubuntu24-8082.tar.gz')
    if args.booking_flow_update or args.calendar_layout_update or args.calendar_day_update or args.dashboard_update or args.motion_update or args.ti_dark_update or args.reports_update:
        guide = ('deploy/ubuntu24/ATUALIZAR-RELATORIOS.md' if args.reports_update else
                 'deploy/ubuntu24/ATUALIZAR-TI-PRETO-SEM-CHAT.md' if args.ti_dark_update else
                 'deploy/ubuntu24/ATUALIZAR-MOVIMENTO-TI.md' if args.motion_update else
                 'deploy/ubuntu24/ATUALIZAR-INDICADORES.md' if args.dashboard_update else
                 'deploy/ubuntu24/ATUALIZAR-RESERVA-POR-DIA.md' if args.calendar_day_update else
                 'deploy/ubuntu24/ATUALIZAR-CALENDARIO-CONTINUO.md' if args.calendar_layout_update else
                 'deploy/ubuntu24/ATUALIZAR-AGENDAMENTO-LOCAL.md')
        paths = [ROOT / name for name in ('requirements.txt', guide)]
        for directory in ('config', 'core', 'templates', 'static'):
            paths.extend((ROOT / directory).rglob('*'))
        if args.ti_dark_update or args.reports_update:
            paths.extend((ROOT / 'tests').rglob('*'))
            paths.extend(ROOT / name for name in ('.env.example', 'deploy/ubuntu24/hnsp.env.example'))
    elif args.return_release_update:
        paths = [ROOT / name for name in ('core/services.py',
                 'core/management/commands/reconcile_returns.py', 'static/calendar.js',
                 'deploy/ubuntu24/ATUALIZAR-DEVOLUCAO-AGENDA.md')]
    elif args.profile_media_update:
        paths = [ROOT / name for name in ('config/urls.py', 'core/models.py', 'core/views.py',
                 'core/forms.py', 'core/profile_preferences.py', 'core/presence.py',
                 'core/migrations/0008_profile_banner_typing.py', 'templates/profile.html',
                 'templates/includes/team_presence.html',
                 'static/profile-media.css', 'static/profile-media.js', 'static/presence.js',
                 'static/hnsp.css', 
                 'deploy/ubuntu24/hnsp.nginx.conf', 'deploy/ubuntu24/ATUALIZAR-PERFIL-BANNER-DIGITACAO.md')]
    elif args.presence_fast_update:
        paths = [ROOT / name for name in ('config/settings.py', 'core/models.py', 'core/views.py',
                 'core/presence.py', 'core/migrations/0006_presence_tabs.py', 'static/presence.js',
                 'deploy/ubuntu24/ATUALIZAR-PRESENCA-RAPIDA.md')]
    elif args.team_update:
        paths = [ROOT / name for name in ('requirements.txt', 'config/settings.py', 'config/urls.py',
                 'core/views.py', 'core/models.py', 'core/forms.py', 'core/profile_preferences.py',
                 'core/presence.py', 'core/migrations/0004_profile_preferences.py',
                 'core/migrations/0005_team_presence.py', 'core/migrations/0006_presence_tabs.py',
                 'core/slack_testing.py', 'core/notifications.py',
                 'templates/base.html', 'templates/profile.html', 'templates/dashboard.html',
                 'templates/equipment_list.html', 'templates/maintenance.html', 'templates/notifications.html',
                 'templates/communications.html', 'templates/slack_test.html', 'templates/includes/avatar.html',
                 'templates/includes/communications_tabs.html', 'templates/includes/equipment_tabs.html',
                 'templates/includes/team_presence.html', 'static/hnsp.css', 'static/presence.js',
                 'deploy/ubuntu24/ATUALIZAR-EQUIPE-TI.md')]
    elif args.profile_photo_update:
        paths = [ROOT / name for name in ('requirements.txt', 'config/urls.py', 'core/views.py',
                 'core/models.py', 'core/forms.py', 'core/profile_preferences.py',
                 'core/migrations/0004_profile_preferences.py', 'core/slack_testing.py', 'core/notifications.py',
                 'templates/base.html', 'templates/profile.html', 'templates/dashboard.html',
                 'templates/includes/avatar.html', 'templates/slack_test.html', 'static/hnsp.css',
                 'deploy/ubuntu24/ATUALIZAR-PERFIL-FOTO.md')]
    elif args.slack_layout_update:
        paths = [ROOT / name for name in ('core/notifications.py', 'deploy/ubuntu24/ATUALIZAR-LAYOUT-SLACK.md')]
    elif args.slack_test_update:
        paths = [ROOT / name for name in ('config/urls.py', 'core/views.py', 'core/forms.py',
                 'core/models.py', 'core/notifications.py', 'core/slack_testing.py',
                 'templates/base.html', 'templates/slack_test.html', 'templates/profile.html',
                 'deploy/ubuntu24/ATUALIZAR-TESTE-SLACK.md')]
    elif args.profile_update:
        paths = [ROOT / name for name in ('config/urls.py', 'core/views.py', 'templates/base.html',
                 'templates/profile.html', 'static/hnsp.css', 'deploy/ubuntu24/ATUALIZAR-PERFIL.md')]
    elif args.tab_update:
        paths = [ROOT / name for name in ('templates/base.html', 'templates/login.html',
                 'templates/profile.html', 'templates/communications.html', 'templates/slack_test.html',
                 'templates/500.html', 'static/images/brand-symbol.svg',
                 'deploy/ubuntu24/ATUALIZAR-ABA.md')]
    elif args.slack_update:
        paths = [ROOT / name for name in ('config/settings.py', 'core/notifications.py',
                 'core/services.py', 'core/models.py', 'core/management/commands/check_slack.py',
                 'core/management/commands/sync_reminders.py', 'deploy/ubuntu24/ATUALIZAR-SLACK.md')]
    elif args.ldap_update:
        paths = [ROOT / name for name in ('config/settings.py', 'core/directory.py', 'deploy/ubuntu24/ATUALIZAR-LDAP.md')]
    elif args.logo_update:
        paths = [ROOT / name for name in ('templates/base.html', 'templates/includes/brand.html',
                 'static/images/brand-symbol.svg', 'static/hnsp.css', 'deploy/ubuntu24/ATUALIZAR-LOGO.md')]
    elif args.layout_update:
        paths = [ROOT / name for name in ('templates/reservation_form.html', 'static/app.css',
                 'static/dark.css', 'deploy/ubuntu24/reiniciar-hnsp.sh', 'deploy/ubuntu24/ATUALIZAR-LAYOUT.md')]
    elif args.schedule_checkout_update:
        paths = [ROOT / name for name in ('core/services.py', 'core/forms.py', 'core/views.py',
                 'core/management/commands/check_clock.py', 'static/calendar.js', 'static/app.css',
                 'static/hnsp.css', 'static/dark.css', 'templates/calendar.html', 'templates/operation.html',
                 'templates/reservation_form.html',
                 'deploy/ubuntu24/ATUALIZAR-AGENDA-RETIRADA.md', 'deploy/ubuntu24/reiniciar-hnsp.sh')]
    elif args.immediate_dark_update:
        paths = [ROOT / name for name in ('core/services.py', 'core/forms.py', 'core/views.py',
                 'core/management/commands/check_clock.py', 'static/app.css', 'static/dark.css',
                 'deploy/ubuntu24/ATUALIZAR-IMEDIATO-ESCURO.md')]
    elif args.time_update:
        paths = [ROOT / name for name in ('core/services.py', 'core/forms.py', 'core/views.py',
                 'core/management/commands/check_clock.py', 'deploy/ubuntu24/ATUALIZAR-HORARIOS.md')]
    else:
        paths = [ROOT / name for name in FILES]
        for directory in DIRECTORIES:
            paths.extend((ROOT / directory).rglob('*'))
    with tarfile.open(archive, 'w:gz') as bundle:
        for path in sorted(set(paths)):
            relative = path.relative_to(ROOT)
            if not path.is_file() or path.is_symlink() or any(part in ('__pycache__', '.pytest_cache', 'tls', 'ca') for part in relative.parts):
                continue
            if path.name == '.env' or path.suffix in ('.pyc', '.sqlite3', '.pem', '.key', '.log'):
                continue
            data = path.read_bytes()
            if path.suffix in TEXT_SUFFIXES:
                data = data.replace(b'\r\n', b'\n')
            info = tarfile.TarInfo('hnsp/' + relative.as_posix())
            info.size, info.mode = len(data), 0o755 if path.suffix == '.sh' else 0o644
            # collectstatic compara datas: TarInfo usa epoch=0 por padrão e
            # faria atualizações serem ignoradas como se fossem arquivos antigos.
            info.mtime = int(path.stat().st_mtime)
            bundle.addfile(info, io.BytesIO(data))
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_name(archive.name + '.sha256').write_text(f'{checksum}  {archive.name}\n', encoding='ascii')
    output.joinpath('reiniciar-hnsp.sh').write_bytes(
        (ROOT / 'deploy/ubuntu24/reiniciar-hnsp.sh').read_bytes().replace(b'\r\n', b'\n'))
    print(archive)


if __name__ == '__main__':
    main()
