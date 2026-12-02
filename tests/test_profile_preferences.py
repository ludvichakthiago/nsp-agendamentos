from io import BytesIO
import pytest
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from core.authentication import apply_identity
from core.models import Audit


def photo_upload():
    image = Image.new('RGB', (400, 300), '#345BF4')
    data = BytesIO()
    image.save(data, 'PNG')
    return SimpleUploadedFile('foto.png', data.getvalue(), content_type='image/png')


@pytest.fixture
def ti(client, admin):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    return client


def test_save_display_name_and_normalized_photo(ti, admin):
    response = ti.post('/ti/perfil/', {'preferred_name': 'Nome da TI', 'photo': photo_upload(), 'is_superuser': 'true', 'email': 'alterado@example.invalid'})
    assert response.status_code == 302
    original_email = admin.email
    admin.refresh_from_db()
    assert admin.display_name == 'Nome da TI'
    assert not admin.is_superuser and admin.email == original_email
    with Image.open(BytesIO(bytes(admin.avatar))) as image:
        assert image.format == 'JPEG' and image.size == (256, 256)
        assert not image.getexif()
    record = Audit.objects.get(action='profile_updated')
    assert record.actor == admin and record.changes['photo_changed']
    response = ti.get('/ti/perfil/foto/')
    assert response.status_code == 200 and response['Content-Type'] == 'image/jpeg'
    assert response['Cache-Control'] == 'private, no-store'
    assert 'avatar-photo' in ti.get('/').content.decode()


def test_clear_preferences_falls_back_to_ad_name(ti, admin):
    ti.post('/ti/perfil/', {'preferred_name': 'Personalizado', 'photo': photo_upload()})
    assert ti.post('/ti/perfil/', {'preferred_name': '', 'remove_photo': 'on'}).status_code == 302
    admin.refresh_from_db()
    assert admin.display_name == (admin.get_full_name() or admin.username)
    assert not admin.avatar
    assert ti.get('/ti/perfil/foto/').status_code == 404


def test_name_change_preserves_photo(ti, admin):
    ti.post('/ti/perfil/', {'preferred_name': 'Primeiro', 'photo': photo_upload()})
    admin.refresh_from_db()
    old_photo = bytes(admin.avatar)
    ti.post('/ti/perfil/', {'preferred_name': 'Segundo'})
    admin.refresh_from_db()
    assert bytes(admin.avatar) == old_photo and admin.preferred_name == 'Segundo'


@pytest.mark.parametrize('file', [
    ('fake.png', b'not an image'),
    ('foto.svg', b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'),
    ('big.jpg', b'x' * (801 * 1024)),
])
def test_invalid_upload_is_rejected(ti, admin, file):
    response = ti.post('/ti/perfil/', {'preferred_name': 'Nao salvar', 'photo': SimpleUploadedFile(*file)})
    assert response.status_code == 200 and response.context['form'].errors
    admin.refresh_from_db()
    assert not admin.preferred_name and not admin.avatar


def test_cannot_upload_and_remove_simultaneously(ti):
    response = ti.post('/ti/perfil/', {'photo': photo_upload(), 'remove_photo': 'on'})
    assert response.status_code == 200 and response.context['form'].non_field_errors()


def test_regular_user_cannot_write_profile_or_read_photo(client, user, admin):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    assert client.post('/ti/perfil/', {'preferred_name': 'Outro', 'photo': photo_upload(), 'user_id': admin.pk}).status_code == 403
    assert client.get('/ti/perfil/foto/').status_code == 403


def test_profile_post_has_csrf_protection(admin):
    client = Client(enforce_csrf_checks=True)
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    assert client.post('/ti/perfil/', {'preferred_name': 'Outro'}).status_code == 403


def test_navigation_theme_and_logout_locations(ti):
    body = ti.get('/').content.decode()
    sidebar = body.split('<aside')[1].split('</aside>')[0]
    topbar = body.split('<header class="topbar">')[1].split('</header>')[0]
    assert 'data-theme-toggle' not in sidebar
    assert 'data-theme-toggle' in topbar and 'Acesso corporativo' not in topbar
    assert 'action="/sair/"' in topbar and 'method="post"' in topbar
    assert 'action="/sair/"' not in sidebar


def test_corporate_sync_does_not_overwrite_preferences(admin):
    from types import SimpleNamespace
    admin.ad_id = 'mock-stable-id'
    admin.preferred_name = 'Minha preferência'
    admin.avatar = b'previous-avatar'
    admin.save()
    identity = SimpleNamespace(stable_id='mock-stable-id', login=admin.username, name='Nome atualizado no AD', email=admin.email,
        department=admin.department, dn='CN=mock,DC=example,DC=invalid', admin=True)
    updated = apply_identity(identity)
    assert updated.display_name == 'Minha preferência' and bytes(updated.avatar) == b'previous-avatar'
    assert updated.get_full_name() == 'Nome atualizado no AD'
