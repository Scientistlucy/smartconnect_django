
# Create your models here.
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    profile_picture = models.URLField(blank=True, null=True)
    is_google_user = models.BooleanField(default=False)
    is_online = models.BooleanField(default=False)  # ✅ Add this
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email