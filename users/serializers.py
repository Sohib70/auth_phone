from rest_framework import serializers, status
from rest_framework.exceptions import ValidationError
from .models import CustomUser, CODE_VERIFIED, DONE, PHOTO_DONE, NEW
from django.core.validators import FileExtensionValidator
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from pageapp.utility import phone_regex
import re



class SignUpSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)
    auth_status = serializers.CharField(required=False, read_only=True)
    phone_number = serializers.CharField(required=True)

    class Meta:
        model = CustomUser
        fields = ['id', 'auth_status', 'phone_number']

    def create(self, validated_data):
        user = super(SignUpSerializer, self).create(validated_data)
        code = user.create_verify_code()
        print(f"VIA_PHONE: {code}")
        user.save()
        return user

    def validate(self, data):
        phone_number = str(data.get('phone_number')).strip()
        if not re.fullmatch(phone_regex, phone_number):
            raise ValidationError({"phone_number": "To‘g‘ri telefon raqam kiriting"})

        if CustomUser.objects.filter(phone_number=phone_number).exists():
            raise ValidationError({"phone_number": "Bu telefon raqami allaqachon ma'lumotlar bazasida bor"})

        return data

    def to_representation(self, instance):
        data = super(SignUpSerializer, self).to_representation(instance)
        data.update(instance.token())
        return data


class ChangeInfoUserSerializer(serializers.Serializer):
    first_name = serializers.CharField(write_only=True, required=True)
    last_name = serializers.CharField(write_only=True, required=True)
    password = serializers.CharField(write_only=True, required=True)
    password_confirm = serializers.CharField(write_only=True, required=True)

    def validate(self, data):
        if data.get('password') != data.get('password_confirm'):
            raise ValidationError({"password_confirm": "Parollar mos emas"})
        return data

    def update(self, instance, validate_data):
        instance.first_name = validate_data.get('first_name', instance.first_name)
        instance.last_name = validate_data.get('last_name', instance.last_name)
        password = validate_data.get('password')
        if password:
            instance.set_password(password)

        if instance.auth_status == CODE_VERIFIED:
            instance.auth_status = DONE

        instance.save()
        return instance


class ImageUserSerializer(serializers.Serializer):
    photo = serializers.ImageField(validators=[FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png'])])

    def update(self, instance, validated_data):
        photo = validated_data.get('photo')
        if photo and instance.auth_status in [DONE, PHOTO_DONE]:
            instance.photo = photo
            instance.auth_status = PHOTO_DONE
            instance.save()
        else:
            raise ValidationError({"msg": "Siz hali tuliq ro‘yxatdan o‘tmagansiz"})
        return instance


class LoginSerializer(serializers.Serializer):
    phone_number = serializers.CharField(required=True)
    password = serializers.CharField(max_length=123)

    def auth_validate(self, data):
        phone_number = data.get('phone_number')
        user = CustomUser.objects.filter(phone_number=phone_number).first()
        if not user:
            raise ValidationError("Bunday telefon raqam mavjud emas")

        user = authenticate(username=user.username, password=data.get('password'))
        if user is None:
            raise ValidationError("Telefon raqam yoki parol noto‘g‘ri")

        self.user = user

    def validate(self, data):
        self.auth_validate(data)
        refresh_token = RefreshToken.for_user(self.user)
        data = {
            'msg': "Login muvaffaqiyatli",
            "access_token": str(refresh_token.access_token),
            "refresh_token": str(refresh_token),
            "status": status.HTTP_200_OK
        }
        return data


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(max_length=450)

class ForgotPasswordSerializer(serializers.Serializer):
    phone_number = serializers.CharField(required=True, write_only=True)

    def auth_validate(self, data):
        phone_number = data.get("phone_number")
        user = CustomUser.objects.filter(phone_number=phone_number).first()
        if user is None:
            raise ValidationError("Siz noto‘g‘ri telefon raqam kiritdingiz")

        if user.auth_status in [NEW, CODE_VERIFIED]:
            raise ValidationError("Siz hali tuliq ro‘yxatdan o‘tmagansiz")

    def validate(self, data):
        self.auth_validate(data)
        super(ForgotPasswordSerializer, self).validate(data)
        return data


class ResetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(required=True)
    password_confirm = serializers.CharField(required=True)

    def validate(self, data):
        if data.get('password') != data.get('password_confirm'):
            raise ValidationError({"password_confirm": "Parollar mos emas"})
        return data
