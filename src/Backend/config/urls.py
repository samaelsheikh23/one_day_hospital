from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse, JsonResponse
from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.views import LoginView
from core.views import AssistantChatView, ContactMessageView


def frontend_index(request):
    frontend_dir = settings.BASE_DIR.parent / 'Frontend'
    for candidate in ('index.html', 'one_day_hospital_damanhour_university_hospital.html'):
        html_path = frontend_dir / candidate
        if html_path.is_file():
            html = html_path.read_text(encoding='utf-8')
            if '<meta name="odh-api-origin"' not in html and '</head>' in html:
                html = html.replace('</head>', '  <meta name="odh-api-origin" content="same-origin" />\n</head>', 1)
            return HttpResponse(html, content_type='text/html; charset=utf-8')
    return JsonResponse({'status': 'ok', 'service': 'One Day Hospital API'})


def frontend_asset(filename, content_type):
    def view(request):
        asset_path = settings.BASE_DIR.parent / 'Frontend' / filename
        if asset_path.is_file():
            return HttpResponse(asset_path.read_text(encoding='utf-8'), content_type=content_type)
        return HttpResponse(status=404)
    return view


def frontend_script(request, name):
    return frontend_asset(f'js/{name}.js', 'application/javascript; charset=utf-8')(request)


def health(request):
    return JsonResponse({'status': 'ok'})


urlpatterns = [
    path('api/health/', health, name='health'),
    path('config.js', frontend_asset('config.js', 'application/javascript; charset=utf-8'), name='frontend-config'),
    path('', frontend_index, name='frontend-index'),
    path('styles.css', frontend_asset('styles.css', 'text/css; charset=utf-8'), name='frontend-css'),
    path('app.js', frontend_asset('app.js', 'application/javascript; charset=utf-8'), name='frontend-js'),
    path('js/<slug:name>.js', frontend_script, name='frontend-script'),
    path('admin/', admin.site.urls),

    path('api/accounts/', include('accounts.urls')),
    path('api/doctors/', include('accounts.doctor_urls')),
    path('api/doctors/', include('schedules.urls')),
    path('api/specialties/', include('specialties.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/settings/', include('core.urls')),
    path('api/assistant/chat/', AssistantChatView.as_view(), name='assistant-chat'),
    path('api/contact/', ContactMessageView.as_view(), name='contact-message'),
    path('api/', include('appointments.urls')),
    path('api/', include('reports.urls')),

    # Login (email + password) and token refresh
    path('api/token/', LoginView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]
