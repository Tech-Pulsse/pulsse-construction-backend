from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView


def health_check(request):
    return JsonResponse({'status': 'ok'})


urlpatterns = [
    path('health/', health_check, name='health-check'),
    path('admin/', admin.site.urls),

    # API docs (staff only, see SPECTACULAR_SETTINGS)
    path('api/schema/', SpectacularAPIView.as_view(), name='api-schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='api-schema'), name='api-docs'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='api-schema'), name='api-redoc'),

    # Apps
    path('api/auth/', include('apps.accounts.urls')),
    path('api/roles/', include('apps.accounts.role_urls')),
    path('api/organizations/', include('apps.organizations.urls')),
    path('api/organizations/', include('apps.cameras.urls')),
    path('api/organizations/', include('apps.events.urls')),
    path('api/', include('apps.edge.urls')),
    path('api/', include('apps.events.edge_urls')),
]
