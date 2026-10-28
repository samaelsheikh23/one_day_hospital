from rest_framework import status
from rest_framework.exceptions import APIException


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'The request conflicts with the current state.'
    default_code = 'conflict'


class SlotUnavailable(Conflict):
    default_detail = 'This time slot is no longer available. Please pick another time.'
    default_code = 'slot_unavailable'


class InvalidTransition(Conflict):
    default_detail = 'This action is not allowed for the appointment in its current state.'
    default_code = 'invalid_transition'
