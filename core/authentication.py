from datetime import timedelta
from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.backends import BaseBackend
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from .directory import ADDirectory, DirectoryUnavailable, InvalidCredentials
from .models import User

def apply_identity(identity):
    first, _, last = identity.name.partition(' ')
    user, _ = User.objects.update_or_create(ad_id=identity.stable_id, defaults={
        'username': identity.login, 'first_name': first, 'last_name': last,
        'email': identity.email, 'department': identity.department, 'directory_dn': identity.dn,
        'is_staff': identity.admin, 'is_superuser': False, 'is_active': True,
        'privilege_checked_at': timezone.now()})
    if user.has_usable_password():
        user.set_unusable_password()
        user.save(update_fields=['password'])
    return user

class CorporateBackend(BaseBackend):
    @sensitive_variables('password')
    def authenticate(self, request, username=None, password=None, demo_account=None, **kwargs):
        if settings.AUTH_MODE == 'demo' and not settings.PRODUCTION:
            accounts = {'usuario': ('demo.usuario', 'Ana', 'Demonstração', False),
                        'administrador': ('demo.admin', 'Bruno', 'Demonstração', True)}
            if demo_account not in accounts:
                return None
            login, first, last, admin = accounts[demo_account]
            user, _ = User.objects.get_or_create(username=login, defaults={'first_name': first,
                'last_name': last, 'department': 'Ambiente fictício', 'is_staff': admin})
            user.set_unusable_password()
            user.is_staff = admin
            user.is_superuser = False
            user.save()
            return user
        try:
            return apply_identity(ADDirectory().authenticate(username, password))
        except InvalidCredentials:
            return None

    def get_user(self, user_id):
        return User.objects.filter(pk=user_id, is_active=True).first()

class PrivilegeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and settings.AUTH_MODE == 'ldap' and request.path not in ('/sair/',):
            user = request.user
            stale = not user.privilege_checked_at or user.privilege_checked_at < timezone.now() - timedelta(seconds=settings.PRIVILEGE_RECHECK_SECONDS)
            if stale:
                try:
                    if not user.ad_id:
                        raise DirectoryUnavailable()
                    identity = ADDirectory().refresh(user.ad_id)
                    request.user = apply_identity(identity)
                except (DirectoryUnavailable, InvalidCredentials):
                    logout(request)
                    return HttpResponse('Não foi possível revalidar seu acesso corporativo. Tente entrar novamente em alguns minutos.', status=503)
        return self.get_response(request)
