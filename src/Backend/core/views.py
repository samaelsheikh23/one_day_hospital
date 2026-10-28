from django.conf import settings as dj_settings
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdmin

from . import services


class PublicSettingsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        data = {k: v for k, v in services.all_settings().items() if k in services.PUBLIC_SETTING_KEYS}
        data['time_zone'] = dj_settings.TIME_ZONE
        return Response(data)


class SystemSettingsView(APIView):
    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [IsAdmin()]

    def get(self, request):
        data = services.all_settings()
        data['time_zone'] = dj_settings.TIME_ZONE
        return Response(data)

    def put(self, request):
        data = services.update_settings(request.data, request.user)
        data['time_zone'] = dj_settings.TIME_ZONE
        return Response(data)

    patch = put


class RolePermissionsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({
            'roles': services.ROLES,
            'resources': services.PERMISSION_RESOURCES,
            'actions': services.PERMISSION_ACTIONS,
            'permissions': services.get_role_permissions(),
        })

    def put(self, request):
        return Response({'permissions': services.update_role_permissions(request.data, request.user)})

    patch = put
