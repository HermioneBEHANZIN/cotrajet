from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "full_name",
            "email",
            "phone",
            "role",
            "photo",
            "average_rating",
            "ratings_count",
            "created_at",
        ]
        read_only_fields = ["id", "average_rating", "ratings_count", "created_at"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "full_name", "email", "phone", "password", "role"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        email = (attrs.get("email") or "").strip()
        phone = (attrs.get("phone") or "").strip()

        if not email and not phone:
            raise serializers.ValidationError(
                "Renseignez au moins une adresse email ou un numéro de téléphone."
            )

        if email and User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError({"email": "Cet email est déjà utilisé."})

        if phone and User.objects.filter(phone=phone).exists():
            raise serializers.ValidationError(
                {"phone": "Ce numéro de téléphone est déjà utilisé."}
            )

        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        identifier = (attrs.get("identifier") or "").strip()
        password = attrs.get("password") or ""

        if not identifier or not password:
            raise serializers.ValidationError(
                "L'identifiant (email ou téléphone) et le mot de passe sont requis."
            )

        user = User.objects.filter(
            Q(email__iexact=identifier) | Q(phone=identifier)
        ).first()

        if user is None or not user.check_password(password):
            raise serializers.ValidationError("Identifiants invalides.")

        if not user.is_active:
            raise serializers.ValidationError("Ce compte est désactivé.")

        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserProfileSerializer(user, context=self.context).data,
        }
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Vehicle

User = get_user_model()


class VehicleSerializer(serializers.ModelSerializer):
    owner_id = serializers.IntegerField(source="owner.id", read_only=True)

    class Meta:
        model = Vehicle
        fields = [
            "id",
            "owner_id",
            "brand",
            "model",
            "color",
            "license_plate",
            "seats",
            "created_at",
        ]
        read_only_fields = ["id", "owner_id", "created_at"]