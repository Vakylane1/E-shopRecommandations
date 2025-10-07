# reco_project/middleware.py
from django.conf import settings
from django.contrib.sessions.middleware import SessionMiddleware
from django.utils.deprecation import MiddlewareMixin


class DualSessionMiddleware(SessionMiddleware):
    """
    Middleware permettant d'utiliser deux cookies de sessions différents :
    - client_sessionid : pour les utilisateurs normaux
    - admin_sessionid  : pour les administrateurs (staff / superuser)
    """

    def process_request(self, request):
        # Vérifie si l'URL concerne le dashboard admin
        if request.path.startswith('/admin-panel/'):
            cookie_name = 'admin_sessionid'
        else:
            cookie_name = 'client_sessionid'

        # On force Django à utiliser ce cookie
        request.session_cookie_name = cookie_name
        self.cookie_name = cookie_name

        return super().process_request(request)

    def process_response(self, request, response):
        # Assurer que le cookie utilisé est cohérent
        request.session_cookie_name = getattr(self, 'cookie_name', settings.SESSION_COOKIE_NAME)
        return super().process_response(request, response)
