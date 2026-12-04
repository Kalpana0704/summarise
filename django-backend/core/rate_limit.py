import os
from datetime import datetime, timedelta, timezone

from firebase_admin import firestore
from rest_framework.exceptions import Throttled
from rest_framework.throttling import BaseThrottle

from core.firebase import get_firestore

MESSAGE = 'Too many quiz generations. Try again in an hour.'


@firestore.transactional
def record_generation(transaction, ref, now, limit):
    state = ref.get(transaction=transaction).to_dict() or {}
    cutoff = now - timedelta(hours=1)
    recent = [stamp for stamp in state.get('attempts', []) if stamp > cutoff]
    if len(recent) >= limit:
        return (min(recent) - cutoff).total_seconds()
    transaction.set(ref, {'attempts': [*recent, now]})
    return None


class GenerationThrottle(BaseThrottle):
    def allow_request(self, request, view):
        db = get_firestore()
        ref = db.collection('quizGenerationLimits').document(request.user.uid)
        limit = max(1, int(os.getenv('RATE_LIMIT_MAX') or 20))
        wait = record_generation(db.transaction(), ref, datetime.now(timezone.utc), limit)
        if wait is not None:
            error = Throttled(wait=wait, detail=MESSAGE)
            error.detail = MESSAGE
            raise error
        return True
