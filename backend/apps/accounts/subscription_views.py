from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from .exceptions import Duplicate
from .models import Device, Subscription
from .permissions import IsConnected
from .subscription_serializers import (
    DeviceSerializer,
    SubscriptionCreateSerializer,
    SubscriptionSerializer,
    SubscriptionUpdateSerializer,
)


# Route 6 : enregistrer le téléphone pour les notifications
class DeviceCreateView(GenericAPIView):
    serializer_class = DeviceSerializer
    permission_classes = [IsConnected]

    @extend_schema(responses={201: DeviceSerializer, 200: DeviceSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # Si un autre compte utilisait ce téléphone, il passe au compte connecté :
        # l'ancien ne doit plus y recevoir ses notifications.
        device, created = Device.objects.update_or_create(
            expo_token=serializer.validated_data["expo_token"],
            defaults={"user": request.user, "platform": serializer.validated_data["platform"]},
        )
        return Response(
            self.get_serializer(device).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


# Route 7 : oublier le téléphone, à la déconnexion
class DeviceDeleteView(APIView):
    permission_classes = [IsConnected]

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, id):
        get_object_or_404(Device, pk=id, user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubscriptionView(GenericAPIView):
    queryset = Subscription.objects.none()  # pour Swagger
    serializer_class = SubscriptionSerializer
    permission_classes = [IsConnected]
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        return (
            Subscription.objects.filter(user=self.request.user)
            .select_related("neighborhood")
            .defer("neighborhood__area")
            .order_by("id")
        )

    def get_subscription(self):
        # L'abonnement d'un autre utilisateur répond 404, comme un abonnement inconnu.
        return get_object_or_404(self.get_queryset(), pk=self.kwargs["id"])


# Routes 8 et 9 : mes abonnements, s'abonner à un quartier
class SubscriptionListView(SubscriptionView):
    @extend_schema(responses=SubscriptionSerializer(many=True))
    def get(self, request):
        return Response(self.get_serializer(self.get_queryset(), many=True).data)

    @extend_schema(request=SubscriptionCreateSerializer, responses={201: SubscriptionSerializer})
    def post(self, request):
        serializer = SubscriptionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        settings = dict(serializer.validated_data)
        subscription, created = Subscription.objects.get_or_create(
            user=request.user, neighborhood=settings.pop("neighborhood"), defaults=settings
        )
        if not created:
            raise Duplicate("Vous êtes déjà abonné à ce quartier.")
        return Response(self.get_serializer(subscription).data, status=status.HTTP_201_CREATED)


# Routes 10 et 11 : modifier un abonnement, se désabonner
class SubscriptionDetailView(SubscriptionView):
    @extend_schema(request=SubscriptionUpdateSerializer, responses=SubscriptionSerializer)
    def patch(self, request, id):
        serializer = SubscriptionUpdateSerializer(self.get_subscription(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(self.get_serializer(serializer.save()).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, id):
        self.get_subscription().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
