from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsConnected

from .models import Notification
from .serializers import NotificationFilterSerializer, NotificationSerializer


# Route 36 : mes notifications
@extend_schema(parameters=[NotificationFilterSerializer])
class NotificationListView(ListAPIView):
    queryset = Notification.objects.none()  # pour Swagger
    serializer_class = NotificationSerializer
    permission_classes = [IsConnected]

    def get_queryset(self):
        filters = NotificationFilterSerializer(data=self.request.query_params.dict())
        filters.is_valid(raise_exception=True)

        queryset = Notification.objects.filter(user=self.request.user).order_by("-sent_at", "-id")
        if filters.validated_data.get("unread"):
            queryset = queryset.filter(read_at=None)
        return queryset


# Route 37 : marquer une notification comme lue
class NotificationReadView(APIView):
    permission_classes = [IsConnected]

    @extend_schema(request=None, responses={204: None})
    def post(self, request, id):
        notification = get_object_or_404(Notification, pk=id, user=request.user)
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# Route 38 : tout marquer comme lu
class NotificationReadAllView(APIView):
    permission_classes = [IsConnected]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        Notification.objects.filter(user=request.user, read_at=None).update(read_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)
