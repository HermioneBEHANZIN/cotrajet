from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models


class UserManager(BaseUserManager):
    def _normalize_phone(self, phone: str | None) -> str | None:
        if not phone:
            return None
        cleaned = "".join(ch for ch in phone.strip() if ch.isdigit() or ch == "+")
        return cleaned or None

    def create_user(self, password: str | None = None, **extra_fields):
        email = extra_fields.get("email")
        phone = extra_fields.get("phone")

        normalized_email = self.normalize_email(email) if email else None
        normalized_phone = self._normalize_phone(phone)

        if not normalized_email and not normalized_phone:
            raise ValueError("Un email ou un numéro de téléphone est obligatoire.")

        if not extra_fields.get("full_name"):
            raise ValueError("Le nom complet est obligatoire.")

        extra_fields["email"] = normalized_email
        extra_fields["phone"] = normalized_phone

        user = self.model(**extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, password: str, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", User.Role.ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Le superutilisateur doit avoir is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Le superutilisateur doit avoir is_superuser=True.")

        return self.create_user(password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        PASSENGER = "passenger", "Passager"
        DRIVER = "driver", "Conducteur"
        BOTH = "both", "Passager et Conducteur"
        ADMIN = "admin", "Administrateur"

    full_name = models.CharField("Nom complet", max_length=150)
    email = models.EmailField("Adresse e-mail", unique=True, blank=True, null=True)
    phone = models.CharField("Numéro de téléphone", max_length=25, unique=True, blank=True, null=True)
    photo = models.ImageField("Photo de profil", upload_to="avatars/", blank=True, null=True)
    role = models.CharField("Rôle", max_length=20, choices=Role.choices, default=Role.BOTH)
    average_rating = models.DecimalField("Note moyenne", max_digits=3, decimal_places=2, default=0.00)
    ratings_count = models.PositiveIntegerField("Nombre d'avis", default=0)

    is_active = models.BooleanField("Actif", default=True)
    is_staff = models.BooleanField("Accès staff/admin", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"

    def clean(self):
        super().clean()
        if not self.email and not self.phone:
            raise ValidationError("Renseignez au moins un email ou un numéro de téléphone.")

    def __str__(self):
        return self.full_name or self.email or self.phone or f"Utilisateur #{self.pk}"


class Vehicle(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="vehicles",
        verbose_name="Propriétaire",
    )
    brand = models.CharField("Marque", max_length=80)
    model = models.CharField("Modèle", max_length=80)
    color = models.CharField("Couleur", max_length=40)
    license_plate = models.CharField("Plaque d'immatriculation", max_length=30, unique=True)
    seats = models.PositiveSmallIntegerField("Nombre de places")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Véhicule"
        verbose_name_plural = "Véhicules"

    def clean(self):
        super().clean()
        if self.seats is not None and self.seats < 1:
            raise ValidationError({"seats": "Le véhicule doit comporter au moins 1 place."})

    def __str__(self):
        return f"{self.brand} {self.model} ({self.license_plate})"
