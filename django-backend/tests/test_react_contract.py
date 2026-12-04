import shutil
import subprocess
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import Mock
from wsgiref.simple_server import make_server

import pytest
from django.core.wsgi import get_wsgi_application
from firebase_admin.auth import InvalidIdTokenError

from apps.quizzes import repository

CLIENT = Path(__file__).resolve().parents[2] / 'client'


@pytest.mark.skipif(
    not shutil.which('node') or not (CLIENT / 'node_modules' / 'vite').is_dir(),
    reason='React contract test requires Node and installed client dependencies',
)
def test_react_api_client_through_vite(monkeypatch, settings):
    """Use real HTTP, Django routing, Vite proxying and the React API module."""
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, '127.0.0.1']
    monkeypatch.setenv('SUMMARIZER_URL', '')
    for key in ('AI_PROVIDER', 'GROQ_API_KEY', 'OLLAMA_ENABLED', 'GEMINI_API_KEY', 'GITHUB_TOKEN', 'OPENAI_API_KEY'):
        monkeypatch.delenv(key, raising=False)

    def verify(token):
        if token not in {'owner-test-token', 'other-test-token'}:
            raise InvalidIdTokenError('Invalid fixture token')
        uid = token.split('-')[0]
        return {'uid': uid, 'email': f'{uid}@example.test'}

    monkeypatch.setattr('core.auth.verify_id_token', verify)
    state = {}
    doc = SimpleNamespace(id='generated', exists=True, to_dict=lambda: dict(state))
    db, quizzes, users = Mock(), Mock(), Mock()
    db.collection.side_effect = {'quizzes': quizzes, 'users': users}.__getitem__
    users.document.return_value.get.return_value.to_dict.return_value = {'displayName': 'Owner'}

    def add_quiz(data):
        state.update(data)
        return None, doc

    quizzes.add.side_effect = add_quiz
    quizzes.document.return_value.get.return_value = doc
    query = quizzes.where.return_value
    query.stream.side_effect = lambda: iter([doc] if state else [])
    query.order_by.return_value.limit.return_value.stream.side_effect = query.stream.side_effect
    query.limit.return_value.stream.side_effect = query.stream.side_effect
    db.transaction.return_value.update.side_effect = lambda ref, changes: state.update(changes)

    monkeypatch.setattr(repository, 'get_firestore', lambda: db)
    monkeypatch.setattr('apps.users.views.get_firestore', lambda: db)
    monkeypatch.setattr(repository, '_update_owned', repository._update_owned.to_wrap)
    monkeypatch.setattr('core.rate_limit.GenerationThrottle.allow_request', lambda *args: True)

    with make_server('127.0.0.1', 0, get_wsgi_application()) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            run = subprocess.run(
                ['node', 'scripts/django-contract.mjs', f'http://127.0.0.1:{server.server_port}'],
                cwd=CLIENT, capture_output=True, text=True, timeout=45, check=False,
            )
        finally:
            server.shutdown()
            thread.join()
    assert run.returncode == 0, run.stdout + run.stderr
