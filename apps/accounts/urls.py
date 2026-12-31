from django.urls import path

from .views import ForgotPasswordView, LoginView, LogoutView, MeView, RefreshView

urlpatterns = [
    path('login/', LoginView.as_view(), name='auth-login'),
    path('logout/', LogoutView.as_view(), name='auth-logout'),
    path('password/forgot/', ForgotPasswordView.as_view(), name='auth-password-forgot'),
    path('token/refresh/', RefreshView.as_view(), name='auth-token-refresh'),
    path('me/', MeView.as_view(), name='auth-me'),
]
