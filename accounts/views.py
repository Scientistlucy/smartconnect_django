from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.conf import settings
from django.contrib.auth import authenticate
from .models import User

# ─────────────────────────────────────────────
# GOOGLE AUTH
# ─────────────────────────────────────────────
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
            'user_id': user.id,
            'is_new_user': is_new,
        })
    except ValueError:
        return Response({'error': 'Invalid Google token'}, status=400)


# ─────────────────────────────────────────────
# MANUAL REGISTER
# ─────────────────────────────────────────────
@api_view(['POST'])
def register(request):
    full_name = request.data.get('full_name', '').strip()
    email = request.data.get('email', '').strip().lower()
    password = request.data.get('password', '')

    # ✅ Validate fields
    if not full_name or not email or not password:
        return Response(
            {'error': 'Full name, email and password are required'},
            status=400
        )

    if len(password) < 6:
        return Response(
            {'error': 'Password must be at least 6 characters'},
            status=400
        )

    # ✅ Check if email already exists
    if User.objects.filter(email=email).exists():
        return Response(
            {'error': 'An account with this email already exists'},
            status=400
        )

    # ✅ Create user
    name_parts = full_name.split()
    first_name = name_parts[0]
    last_name = ' '.join(name_parts[1:]) if len(name_parts) > 1 else ''

    user = User.objects.create_user(
        username=email,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
    )

    return Response({
        'message': '✅ Account created successfully! Please log in.',
    }, status=201)


# ─────────────────────────────────────────────
# MANUAL LOGIN
# ─────────────────────────────────────────────
@api_view(['POST'])
def login(request):
    email = request.data.get('email', '').strip().lower()
    password = request.data.get('password', '')

    # ✅ Validate fields
    if not email or not password:
        return Response(
            {'error': 'Email and password are required'},
            status=400
        )

    # ✅ Authenticate user
    user = authenticate(username=email, password=password)

    if user is None:
        return Response(
            {'error': 'Invalid email or password'},
            status=401
        )

    # ✅ Generate tokens
    refresh = RefreshToken.for_user(user)
    return Response({
        'access_token': str(refresh.access_token),
        'refresh_token': str(refresh),
        'email': user.email,
        'name': user.get_full_name(),
        'user_id': user.id,
    })