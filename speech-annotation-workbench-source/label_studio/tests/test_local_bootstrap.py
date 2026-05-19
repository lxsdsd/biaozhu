import pytest

from core.bootstrap import LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY

pytestmark = pytest.mark.django_db


def test_explicit_logout_blocks_local_auto_bootstrap(client, monkeypatch):
    monkeypatch.setenv('LOCAL_BOOTSTRAP_ENABLED', 'true')

    response = client.get('/', HTTP_HOST='localhost')
    assert response.status_code in {200, 302}
    assert '_auth_user_id' in client.session

    response = client.get('/logout', HTTP_HOST='localhost')
    assert response.status_code == 302
    assert client.session.get(LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY) is True
    assert '_auth_user_id' not in client.session

    response = client.get('/user/login/', HTTP_HOST='localhost')
    assert response.status_code == 200
    assert '_auth_user_id' not in client.session


def test_manual_login_clears_local_bootstrap_logout_marker(client, monkeypatch):
    monkeypatch.setenv('LOCAL_BOOTSTRAP_ENABLED', 'true')

    response = client.get('/', HTTP_HOST='localhost')
    assert response.status_code in {200, 302}
    assert '_auth_user_id' in client.session

    response = client.get('/logout', HTTP_HOST='localhost')
    assert response.status_code == 302
    assert client.session.get(LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY) is True

    response = client.post(
        '/user/login/',
        data={'email': 'admin@localhost', 'password': 'ChangeMe123!'},
        HTTP_HOST='localhost',
    )
    assert response.status_code == 302
    assert client.session.get(LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY) is None
    assert '_auth_user_id' in client.session
