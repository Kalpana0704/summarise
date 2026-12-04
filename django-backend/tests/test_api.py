from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from firebase_admin.auth import InvalidIdTokenError
from rest_framework.test import APIClient

from apps.quizzes import repository
from core.rate_limit import record_generation


@pytest.fixture
def client():
    return APIClient(enforce_csrf_checks=True)


@pytest.fixture
def authorized(client, monkeypatch):
    def verify(token):
        assert token == 'test-token'
        return {'uid': 'owner', 'email': 'owner@example.test'}
    monkeypatch.setattr('core.auth.verify_id_token', verify)
    client.credentials(HTTP_AUTHORIZATION='Bearer test-token')
    return client


def test_health_and_redirect(client, settings):
    assert client.get('/health').json() == {'status': 'ok', 'service': 'story-quiz-api'}
    assert client.get('/').url == settings.CLIENT_URL
    assert client.get('/health').headers['X-Frame-Options'] == 'DENY'


@pytest.mark.parametrize('path', ['/api/users/me', '/api/quizzes', '/api/quizzes/quiz'])
def test_requires_token(client, path):
    response = client.get(path)
    assert response.status_code == 401
    assert response.json() == {'error': 'Missing or invalid authorization header'}


def test_invalid_token(client, monkeypatch):
    monkeypatch.setattr('core.auth.verify_id_token', Mock(side_effect=InvalidIdTokenError('bad token')))
    response = client.get('/api/users/me', HTTP_AUTHORIZATION='Bearer bad')
    assert response.status_code == 401
    assert response.json()['error'] == 'Invalid or expired token'
    assert response.headers['WWW-Authenticate'] == 'Bearer'


def test_cors(client):
    response = client.options('/api/quizzes/generate', HTTP_ORIGIN='http://localhost:5173',
                              HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST')
    assert response.headers['Access-Control-Allow-Origin'] == 'http://localhost:5173'


def test_generate_and_validate(authorized, monkeypatch):
    monkeypatch.setattr('core.rate_limit.GenerationThrottle.allow_request', lambda *args: True)
    create = Mock(return_value={'id': 'created'})
    monkeypatch.setattr(repository, 'create_quiz', create)
    monkeypatch.setattr('apps.quizzes.views.generate_quiz', Mock(return_value={'summary': 'Summary', 'questions': []}))
    response = authorized.post('/api/quizzes/generate', {'text': 'short'}, format='json')
    assert response.status_code == 400
    assert response.json()['error'] == 'Story must be at least 50 characters'
    assert not create.called
    story = 'A traveler found a letter and read it in the quiet forest.'
    response = authorized.post('/api/quizzes/generate', {'text': story}, format='json')
    assert response.status_code == 201
    assert response.json() == {'quiz': {'id': 'created'}}
    assert create.call_args.args[:4] == ('owner', story, 'medium', None)


def test_list_and_detail(authorized, monkeypatch):
    monkeypatch.setattr(repository, 'list_quizzes', Mock(return_value=[{'id': 'a'}]))
    assert authorized.get('/api/quizzes').json() == {'quizzes': [{'id': 'a'}]}
    db = Mock()
    monkeypatch.setattr(repository, 'get_firestore', lambda: db)
    ref = db.collection.return_value.document.return_value
    ref.get.return_value = SimpleNamespace(exists=False)
    assert authorized.get('/api/quizzes/a').status_code == 404
    ref.get.return_value = SimpleNamespace(exists=True, to_dict=lambda: {'userId': 'another'})
    assert authorized.get('/api/quizzes/a').status_code == 403
    ref.get.return_value = SimpleNamespace(exists=True, to_dict=lambda: {'userId': 'owner'})
    assert authorized.get('/api/quizzes/a').json()['quiz']['id'] == 'a'


def test_score_and_sharing(authorized, monkeypatch):
    update = Mock(side_effect=lambda uid, id, changes, **kwargs: changes)
    monkeypatch.setattr(repository, 'update_quiz', update)
    path = '/api/quizzes/a'
    for value in ('2', True, 6):
        assert authorized.patch(f'{path}/score', {'score': value}, format='json').status_code == 400
    assert authorized.patch(f'{path}/score', {'score': 3}, format='json').json() == {'success': True, 'score': 3}
    assert update.call_args.args[:2] == ('owner', 'a')
    assert authorized.post(f'{path}/share').json() == {'isShared': True}
    assert update.call_args.kwargs == {'enable_sharing': True}
    assert authorized.delete(f'{path}/share').json() == {'isShared': False}


def test_public_quiz_filters_fields(client, monkeypatch):
    db = Mock()
    monkeypatch.setattr(repository, 'get_firestore', lambda: db)
    query = db.collection.return_value.where.return_value.limit.return_value
    data = {'userId': 'owner', 'score': 3, 'title': 'Quiz', 'isShared': True}
    query.stream.return_value = [SimpleNamespace(id='a', to_dict=lambda: data)]
    quiz = client.get('/api/quizzes/share/link').json()['quiz']
    assert quiz['title'] == 'Quiz'
    assert {'userId', 'score', 'completedAt', 'isShared'}.isdisjoint(quiz)
    data['isShared'] = False
    assert client.get('/api/quizzes/share/link').status_code == 404


def test_profile(authorized, monkeypatch):
    db = Mock()
    monkeypatch.setattr('apps.users.views.get_firestore', lambda: db)
    docs = [SimpleNamespace(to_dict=lambda score=score: {'score': score}) for score in (None, 2, 3)]
    monkeypatch.setattr('apps.users.views.user_quizzes', lambda uid: SimpleNamespace(stream=lambda: docs))
    ref = db.collection.return_value.document.return_value
    ref.get.return_value.to_dict.return_value = None
    profile = authorized.get('/api/users/me').json()['user']
    assert profile == {'uid': 'owner', 'email': 'owner@example.test', 'displayName': 'owner',
                       'quizzesTaken': 3, 'quizzesCompleted': 2, 'averageScore': 2.5}
    ref.create.assert_called_once()


def test_rate_limit_response(authorized, monkeypatch):
    db = Mock()
    monkeypatch.setattr('core.rate_limit.get_firestore', lambda: db)
    monkeypatch.setattr('core.rate_limit.record_generation', lambda *args: 42)
    response = authorized.post('/api/quizzes/generate', {}, format='json')
    assert response.status_code == 429
    assert response.headers['Retry-After'] == '42'
    assert response.json() == {'error': 'Too many quiz generations. Try again in an hour.'}
    db.collection.return_value.document.assert_called_once_with('owner')


def test_rate_limit_window():
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    ref, transaction = Mock(), Mock()
    stamps = []
    ref.get.return_value.to_dict.side_effect = lambda: {'attempts': stamps}
    transaction.set.side_effect = lambda ref, data: stamps.__setitem__(slice(None), data['attempts'])
    callback = record_generation.to_wrap
    for _ in range(20):
        assert callback(transaction, ref, now, 20) is None
    assert callback(transaction, ref, now, 20) == 3600
    assert callback(transaction, ref, now + timedelta(hours=1), 20) is None


def test_quiz_lifecycle(authorized, monkeypatch):
    from datetime import datetime

    monkeypatch.setenv('SUMMARIZER_URL', '')
    for key in ('AI_PROVIDER', 'GROQ_API_KEY', 'OLLAMA_ENABLED', 'GEMINI_API_KEY', 'GITHUB_TOKEN', 'OPENAI_API_KEY'):
        monkeypatch.delenv(key, raising=False)

    db = Mock()
    quizzes = db.collection.return_value
    ref = quizzes.document.return_value
    state = {}
    doc = SimpleNamespace(id='generated', exists=True, to_dict=lambda: dict(state))
    ref.get.return_value = doc
    quizzes.add.side_effect = lambda data: (state.update(data), doc)
    query = quizzes.where.return_value
    query.order_by.return_value.limit.return_value.stream.return_value = [doc]
    query.limit.return_value.stream.return_value = [doc]
    db.transaction.return_value.update.side_effect = lambda ref, changes: state.update(changes)

    monkeypatch.setattr(repository, 'get_firestore', lambda: db)
    monkeypatch.setattr(repository, '_update_owned', repository._update_owned.to_wrap)
    monkeypatch.setattr('core.rate_limit.GenerationThrottle.allow_request', lambda *args: True)
    story = 'Mara found a lantern in the forest. A silver stream led her to the old village.'
    response = authorized.post('/api/quizzes/generate', {'text': story}, format='json')
    assert response.status_code == 201
    quiz = response.json()['quiz']
    assert len(quiz['questions']) == 5
    assert quiz['userId'] == 'owner'
    assert authorized.get('/api/quizzes').json() == {'quizzes': [quiz]}
    path = '/api/quizzes/generated'
    assert authorized.get(path).json() == {'quiz': quiz}
    assert authorized.patch(path + '/score', {'score': 4}, format='json').json()['score'] == 4
    assert isinstance(state['completedAt'], datetime)
    share = authorized.post(path + '/share').json()
    assert share == {'shareId': quiz['shareId'], 'isShared': True}
    public_path = '/api/quizzes/share/' + share['shareId']
    public = APIClient()
    assert public.get(public_path).json()['quiz']['questions'] == quiz['questions']
    assert authorized.delete(path + '/share').json() == {'isShared': False}
    assert public.get(public_path).status_code == 404


def test_json_size_limit(authorized, monkeypatch):
    monkeypatch.setattr('core.rate_limit.GenerationThrottle.allow_request', lambda *args: True)
    response = authorized.post('/api/quizzes/generate', {'text': 'x' * (1024 * 1024)}, format='json')
    assert response.status_code == 413
    assert response.json() == {'error': 'request entity too large'}


@pytest.mark.parametrize('data,valid', [
    ({'text': ''}, False),
    ({'text': '\U0001f4da' * 24}, False),
    ({'text': '\U0001f4da' * 25}, True),
    ({'text': '\U0001f4da' * 7500}, True),
    ({'text': '\U0001f4da' * 7501}, False),
    ({'text': 'x' * 50, 'title': '\U0001f4da' * 61}, False),
])
def test_generation_matches_express_string_length(data, valid):
    from apps.quizzes.serializers import GenerateSerializer

    assert GenerateSerializer(data=data).is_valid() is valid
