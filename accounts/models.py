from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from PIL import Image, UnidentifiedImageError


MAX_PROFILE_PICTURE_SIZE = 5 * 1024 * 1024
MAX_PROFILE_PICTURE_DIMENSION = 4096


def validate_profile_picture(file):
    if file.size > MAX_PROFILE_PICTURE_SIZE:
        raise ValidationError("Profile picture must be 5 MB or smaller.")

    try:
        image = Image.open(file)

        if (
            image.width > MAX_PROFILE_PICTURE_DIMENSION
            or image.height > MAX_PROFILE_PICTURE_DIMENSION
        ):
            raise ValidationError(
                "Profile picture dimensions must be "
                "4096x4096 pixels or smaller."
            )

        image.verify()
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
    ):
        raise ValidationError("Upload a valid image file.")

    file.seek(0)


# Stores profile information
# that does not belong directly on Django's User model.
class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    profile_picture = models.FileField(
        upload_to="profile_pictures/",
        blank=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=[
                    "jpg",
                    "jpeg",
                    "png",
                    "gif",
                    "webp",
                ]
            ),
            validate_profile_picture,
        ],
    )

    def __str__(self):
        return f"{self.user.username} profile"
