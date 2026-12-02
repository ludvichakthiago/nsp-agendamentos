from scripts.clean_generated import candidates, safe_file


def test_cleanup_preserves_runtime_data_and_current_packages(tmp_path):
    for name in ('manage.py', 'config/settings.py', 'config/__pycache__/settings.pyc',
                 'core/migrations/0001_initial.py', '.env', 'demo.sqlite3',
                 'staticfiles/app.css', '.venv/keep.pyc', 'uploads/photo.jpg',
                 'dist/hnsp-reserva-por-dia-update.tar.gz', 'dist/hnsp-ubuntu24-8082.tar.gz',
                 'dist/custom-backup.tar.gz', 'dist/hnsp-aba-update.tar.gz',
                 'dist/hnsp-aba-update.tar.gz.sha256'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'test')
    assert {str(path.relative_to(tmp_path)).replace('\\', '/') for path in candidates(tmp_path)} == {
        'config/__pycache__/settings.pyc', 'dist/hnsp-aba-update.tar.gz',
        'dist/hnsp-aba-update.tar.gz.sha256'}


def test_cleanup_rejects_outside_boundary(tmp_path):
    path = tmp_path / 'outside.txt'
    path.write_text('preserve')
    boundary = tmp_path / 'project'
    boundary.mkdir()
    assert not safe_file(path, boundary)


def test_cleanup_rejects_unrecognized_project(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        candidates(tmp_path)
