from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import SystemSetting
from core.permissions import IsAdmin
from core.services import SETTING_DEFAULTS, SETTING_RULES, SettingError


def _current_settings() -> dict:
    stored = dict(SystemSetting.objects.values_list("key", "value"))
    return {
        key: {"value": stored.get(key, default), "default": default, "description": SETTING_RULES[key][0]}
        for key, default in SETTING_DEFAULTS.items()
    }


class SettingsView(APIView):
    """Admin: GET every system setting; PUT a partial {key: value} object to change some of them."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(_current_settings())

    def put(self, request):
        data = request.data
        if not isinstance(data, dict):
            raise ValidationError("Send a JSON object of {setting_key: value}.")
        for key, value in data.items():
            if key not in SETTING_RULES:
                raise ValidationError({key: "Unknown setting."})
            description, rule = SETTING_RULES[key]
            try:
                value = rule(value)
            except SettingError as exc:
                raise ValidationError({key: str(exc)}) from None
            SystemSetting.objects.update_or_create(
                key=key, defaults={"value": value, "description": description, "updated_by": request.user}
            )
        return Response(_current_settings())
