import pytest


def test_shared_login_includes_motion(client):
    page = client.get('/entrar/').content.decode()
    assert 'data-ui-motion="login"' in page
    assert 'motion.js' in page and 'motion.css' in page


@pytest.mark.parametrize('path', ['/', '/calendario/', '/ti/perfil/', '/ti/equipamentos/', '/ti/avisos/'])
def test_ti_pages_include_motion(client, admin, path):
    client.force_login(admin, backend='core.authentication.CorporateBackend')
    page = client.get(path).content.decode()
    assert 'data-ui-motion="ti"' in page
    assert 'motion.js' in page and 'motion.css' in page


@pytest.mark.parametrize('path', ['/', '/calendario/', '/reservas/nova/'])
def test_regular_user_receives_shared_motion(client, user, path):
    client.force_login(user, backend='core.authentication.CorporateBackend')
    page = client.get(path).content.decode()
    assert 'data-ui-motion="user"' in page
    assert 'motion.js' in page and 'motion.css' in page
