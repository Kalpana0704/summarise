import logging

from rest_framework.exceptions import ParseError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def first_error(detail):
    if isinstance(detail, dict):
        return first_error(next(iter(detail.values()), 'Request failed'))
    if isinstance(detail, list):
        return first_error(detail[0]) if detail else 'Request failed'
    return str(detail)


def storylit_exception_handler(exc, context):
    if isinstance(exc, ParseError):
        return Response({'error': 'Failed to parse AI response'}, status=502)
    response = exception_handler(exc, context)
    if response is None:
        logger.error('Unhandled API error (%s)', type(exc).__name__)
        return Response({'error': 'Internal server error'}, status=500)
    data = response.data
    response.data = {'error': first_error(data.get('detail', data) if isinstance(data, dict) else data)}
    return response
