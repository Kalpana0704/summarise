from datetime import datetime, timezone
from uuid import uuid4

from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from rest_framework.exceptions import NotFound, PermissionDenied

from core.firebase import get_firestore


def quiz_document(id, data, *, public=False):
    result = {'id': id}
    for key in ('title', 'storyPreview', 'difficulty', 'summary', 'questions'):
        if key in data:
            result[key] = data[key]
    total = data.get('totalQuestions')
    questions = data.get('questions')
    if total is None:
        total = len(questions) if questions is not None else 5
    result['totalQuestions'] = total
    for key in ('createdAt', 'completedAt'):
        if public and key == 'completedAt':
            continue
        value = data.get(key)
        if isinstance(value, datetime):
            value = value.astimezone(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        result[key] = value
    if not public:
        result.update(userId=data.get('userId'), score=data.get('score'),
                      shareId=data.get('shareId'), isShared=data.get('isShared') or False)
    return result


def create_quiz(uid, text, difficulty, title, generated):
    now = datetime.now(timezone.utc)
    questions = generated['questions']
    data = {
        'userId': uid,
        'title': title if title is not None else f'Quiz – {now.month}/{now.day}/{now.year}',
        'storyPreview': text[:120] + ('…' if len(text) > 120 else ''),
        'difficulty': difficulty,
        'summary': generated['summary'],
        'questions': questions,
        'score': None,
        'totalQuestions': len(questions),
        'shareId': str(uuid4()),
        'isShared': False,
        'createdAt': now,
        'completedAt': None,
    }
    _, ref = get_firestore().collection('quizzes').add(data)
    return quiz_document(ref.id, data)


def user_quizzes(uid):
    return get_firestore().collection('quizzes').where(filter=FieldFilter('userId', '==', uid))


def list_quizzes(uid):
    query = user_quizzes(uid).order_by('createdAt', direction='DESCENDING').limit(50)
    return [quiz_document(doc.id, doc.to_dict()) for doc in query.stream()]


def _owned_data(snapshot, uid):
    if not snapshot.exists:
        raise NotFound('Quiz not found')
    data = snapshot.to_dict()
    if data.get('userId') != uid:
        raise PermissionDenied('Access denied')
    return data


def get_quiz(uid, id):
    ref = get_firestore().collection('quizzes').document(id)
    return quiz_document(id, _owned_data(ref.get(), uid))


def shared_quiz(share_id):
    query = get_firestore().collection('quizzes').where(filter=FieldFilter('shareId', '==', share_id)).limit(1)
    for doc in query.stream():
        data = doc.to_dict()
        if data.get('isShared'):
            return quiz_document(doc.id, data, public=True)
    raise NotFound('Shared quiz not found or sharing is disabled')


@firestore.transactional
def _update_owned(transaction, ref, uid, changes, enable_sharing):
    data = _owned_data(ref.get(transaction=transaction), uid)
    if enable_sharing:
        changes = {**changes, 'shareId': data.get('shareId') or str(uuid4())}
    transaction.update(ref, changes)
    return changes


def update_quiz(uid, id, changes, *, enable_sharing=False):
    db = get_firestore()
    ref = db.collection('quizzes').document(id)
    return _update_owned(db.transaction(), ref, uid, changes, enable_sharing)
