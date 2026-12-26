"""Comptes, téléphones et abonnements — responsable : Nane."""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

from .phones import normalize_phone


class UserManager(BaseUserManager):
    def create_user(self, phone, password=None, **extra):
        if not phone:
            raise ValueError("Le numéro de téléphone est obligatoire.")
        user = self.model(phone=normalize_phone(phone) or phone, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra):
        extra.setdefault("role", User.Role.ADMIN)
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(phone, password, **extra)

    def get_by_natural_key(self, phone):
        """Utilisé à la connexion (API et admin) : accepte 36000000 comme +22236000000."""
        normalized = normalize_phone(phone)
        user = self.filter(phone=normalized).first() if normalized else None
        # Comptes enregistrés avant la normalisation : numéro tel quel, ou sans +222.
        return user or self.get(phone__in=[phone, (normalized or phone).removeprefix("+222")])


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        CITIZEN = "citizen", "Citoyen"
        AGENT = "agent", "Agent"
        MODERATOR = "moderator", "Modérateur"
        ADMIN = "admin", "Admin"

    class Operator(models.TextChoices):
        SOMELEC = "somelec", "SOMELEC"
        SNDE = "snde", "SNDE"

    class Language(models.TextChoices):
        AR = "ar", "العربية"
        FR = "fr", "Français"

    phone = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=120)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CITIZEN)
    operator = models.CharField(max_length=10, choices=Operator.choices, null=True, blank=True)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.FR)
    reliability = models.DecimalField(max_digits=3, decimal_places=2, default=1.00)
    is_blocked = models.BooleanField(default=False)
    blocked_reason = models.CharField(max_length=280, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.phone})"


class Subscription(models.Model):
    class Types(models.TextChoices):
        WATER = "water", "Eau"
        POWER = "power", "Électricité"
        BOTH = "both", "Les deux"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subscriptions")
    neighborhood = models.ForeignKey("geo.Neighborhood", on_delete=models.CASCADE, related_name="subscriptions")
    types = models.CharField(max_length=5, choices=Types.choices, default=Types.BOTH)
    notify_end = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "neighborhood"], name="unique_subscription")]


class Device(models.Model):
    class Platform(models.TextChoices):
        ANDROID = "android", "Android"
        IOS = "ios", "iOS"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="devices")
    expo_token = models.CharField(max_length=255, unique=True)
    platform = models.CharField(max_length=7, choices=Platform.choices)
