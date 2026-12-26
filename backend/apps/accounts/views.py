from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .exceptions import AccountBlocked, Duplicate
from .models import User
from .permissions import IsConnected
from .serializers import (
    AccessSerializer,
    LoginSerializer,
    ProfileSerializer,
    RefreshSerializer,
    RegisterSerializer,
    SessionSerializer,
    UserSerializer,
)


def session_response(user, http_status):
    refresh = RefreshToken.for_user(user)
    session = {"user": user, "access": str(refresh.access_token), "refresh": str(refresh)}
    return Response(SessionSerializer(session).data, status=http_status)


class PublicAuthView(GenericAPIView):
    # Un vieux jeton dans l'en-tête ne doit pas empêcher de se reconnecter.
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        # Sans cet en-tête, DRF transforme les 401 en 403.
        return 'Bearer realm="api"'

    def validated(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


# Route 1 : inscription
class RegisterView(PublicAuthView):
    serializer_class = RegisterSerializer

    @extend_schema(summary="Créer un compte citoyen", responses={201: SessionSerializer})
    def post(self, request):
        data = self.validated(request)
        try:
            with transaction.atomic():
                user = User.objects.create_user(**data)
        except IntegrityError as exc:
            raise Duplicate("Ce numéro a déjà un compte.") from exc
        return session_response(user, status.HTTP_201_CREATED)


# Route 2 : connexion
class LoginView(PublicAuthView):
    serializer_class = LoginSerializer

    @extend_schema(summary="Se connecter", responses={200: SessionSerializer})
    def post(self, request):
        user = authenticate(request, **self.validated(request))
        if user is None:
            raise AuthenticationFailed("Numéro ou mot de passe incorrect.")
        if user.is_blocked:
            raise AccountBlocked()
        return session_response(user, status.HTTP_200_OK)


# Route 3 : nouveau jeton d'accès
class RefreshView(PublicAuthView):
    serializer_class = RefreshSerializer

    @extend_schema(summary="Rafraîchir le jeton d'accès", responses={200: AccessSerializer})
    def post(self, request):
        try:
            refresh = RefreshToken(self.validated(request)["refresh"])
        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc
        # simplejwt ne relit pas le compte ici : il peut avoir été supprimé ou bloqué depuis.
        user = User.objects.filter(pk=refresh.get(jwt_settings.USER_ID_CLAIM), is_active=True).first()
        if user is None:
            raise AuthenticationFailed("Compte introuvable.")
        if user.is_blocked:
            raise AccountBlocked()
        return Response({"access": str(refresh.access_token)})


# Routes 4 et 5 : mon profil
class MeView(GenericAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsConnected]

    @extend_schema(summary="Mon profil", responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(summary="Modifier mon nom ou ma langue", responses=UserSerializer)
    def patch(self, request):
        serializer = self.get_serializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(UserSerializer(serializer.save()).data)
