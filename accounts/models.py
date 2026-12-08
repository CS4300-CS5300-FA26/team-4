from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models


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
            )
        ],
    )

    def __str__(self):
        return f"{self.user.username} profile"