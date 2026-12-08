from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models


MAX_PROFILE_PICTURE_SIZE = 5 * 1024 * 1024


def validate_profile_picture(file):
    if file.size > MAX_PROFILE_PICTURE_SIZE:
        raise ValidationError("Profile picture must be 5 MB or smaller.")

    header = file.read(12)
    file.seek(0)
    name = file.name.lower()

    valid_image = (
        (name.endswith((".jpg", ".jpeg")) and header.startswith(b"\xff\xd8\xff"))
        or (name.endswith(".png") and header.startswith(b"\x89PNG\r\n\x1a\n"))
        or (name.endswith(".gif") and header.startswith((b"GIF87a", b"GIF89a")))
        or (
            name.endswith(".webp")
            and header.startswith(b"RIFF")
            and header[8:12] == b"WEBP"
        )
    )

    if not valid_image:
        raise ValidationError("Upload a valid image file.")


# Stores profile information that does not belong directly on Django's User model.
class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    # Store profile pictures without adding any new project dependencies.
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