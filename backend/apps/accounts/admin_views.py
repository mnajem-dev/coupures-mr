import re

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.response import Response

from .admin_serializers import AdminUserFilterSerializer, AdminUserSerializer, AdminUserUpdateSerializer
from .models import User
from .permissions import IsAdmin
from .phones import clean_phone


# Route 12 : liste des utilisateurs
@extend_schema(parameters=[AdminUserFilterSerializer])
class AdminUserListView(ListAPIView):
    queryset = User.objects.order_by("-created_at", "-id")
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdmin]

    def filter_queryset(self, queryset):
        filters = AdminUserFilterSerializer(data=self.request.query_params.dict())
        filters.is_valid(raise_exception=True)

        if role := filters.validated_data.get("role"):
            queryset = queryset.filter(role=role)
        if search := filters.validated_data.get("search"):
            matches = Q(full_name__icontains=search)
            phone = clean_phone(search)
            if re.fullmatch(r"\+?[0-9]+", phone):
                matches |= Q(phone__contains=phone)
            queryset = queryset.filter(matches)
        return queryset


# Route 13 : changer le rôle, l'opérateur ou le blocage
class AdminUserDetailView(GenericAPIView):
    queryset = User.objects.all()
    serializer_class = AdminUserUpdateSerializer
    permission_classes = [IsAdmin]

    @extend_schema(responses=AdminUserSerializer)
    @transaction.atomic
    def patch(self, request, id):
        user = get_object_or_404(User.objects.select_for_update(), pk=id)
        serializer = self.get_serializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.check_protected(user, serializer.validated_data)
        return Response(AdminUserSerializer(serializer.save()).data)

    def check_protected(self, user, changes):
        role = changes.get("role", user.role)
        # Un admin qui perd son propre accès ne pourrait plus le rétablir.
        if user == self.request.user and role != User.Role.ADMIN:
            raise PermissionDenied("Vous ne pouvez pas changer votre propre rôle.")
        # Même règle que la route 35. Pour bloquer un admin, il faut d'abord lui retirer ce rôle.
        if changes.get("is_blocked") and (role == User.Role.ADMIN or user.is_superuser):
            raise PermissionDenied("Ce compte administrateur est protégé.")
