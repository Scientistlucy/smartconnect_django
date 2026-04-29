from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.conf import settings
from .models import User

@api_view(['POST'])
def google_auth(request):
    token = request.data.get('id_token')
    if not token:
        return Response({'error': 'No token'}, status=400)
    try:
        google_info = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID
        )
        email = google_info['email']
        name = google_info.get('name', '')
        picture = google_info.get('picture', '')
        first_name = name.split()[0] if name else ''
        last_name = name.split()[-1] if len(name.split()) > 1 else ''

        user, is_new = User.objects.get_or_create(
            email=email,
            defaults={
                'username': email,
                'first_name': first_name,
                'last_name': last_name,
                'profile_picture': picture,
                'is_google_user': True,
            }
        )
        refresh = RefreshToken.for_user(user)
        return Response({
            'access_token': str(refresh.access_token),
            'refresh_token': str(refresh),
            'email': email,
            'name': name,
            'is_new_user': is_new,
        })
    except ValueError:
        return Response({'error': 'Invalid Google token'}, status=400)