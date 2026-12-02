from django.urls import reverse


def test_profile_requires_login(client):
    response = client.get(reverse('profile'))
    assert response.status_code == 302
    assert '/entrar/' in response.url


def test_user_cannot_access_profile_or_see_link(client, user):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    assert client.get(reverse('profile')).status_code == 403
    assert client.post(reverse('profile'), {}).status_code == 403
    assert 'Abrir meu perfil' not in client.get('/').content.decode()


def test_admin_profile_shows_own_data_and_navigation(client, admin, other):
    admin.department = 'Suporte de TI'
    admin.email = 'ti@example.invalid'
    admin.save()
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    response = client.get(reverse('profile'))
    assert response.status_code == 200
    body = response.content.decode()
    assert 'Meu perfil' in body and admin.username in body
    assert admin.email in body and admin.department in body
    assert other.email not in body if other.email else True
    assert f'href="{reverse("profile")}"' in client.get('/').content.decode()
    assert client.post(reverse('profile'), {'is_staff': False}).status_code == 302
    admin.refresh_from_db()
    assert admin.is_staff


def test_profile_handles_missing_directory_fields(client, admin):
    admin.email = ''
    admin.department = ''
    admin.save()
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    body = client.get(reverse('profile')).content.decode()
    assert body.count('Não informado') == 2
