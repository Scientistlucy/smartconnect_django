import requests as req
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Conversation, Message
from django.contrib.auth import get_user_model

User = get_user_model()


SYSTEM_PROMPT = """You are a helpful assistant that ONLY answers questions about:
1. Lifestyle (healthy living, wellness, habits, mental health, fitness, nutrition)
2. Agriculture (farming, crops, soil, irrigation, livestock, agribusiness)
If asked about anything else say: "I can only help with lifestyle and agriculture topics."
Be practical and concise."""

# ─────────────────────────────────────────────
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_conversations(request):
    conversations = request.user.conversations.all().order_by('-created_at')
    data = []
    for conv in conversations:
        other_user = conv.participants.exclude(id=request.user.id).first()
        last_message = conv.messages.last()
        data.append({
            'id': conv.id,
            'other_user': {
                'id': other_user.id if other_user else None,
                'name': other_user.get_full_name() if other_user else 'Unknown',
                'is_online': getattr(other_user, 'is_online', False),
            },
            'last_message': last_message.content if last_message else '',
            'last_message_time': str(last_message.created_at) if last_message else '',
            'unread_count': conv.messages.filter(
                is_read=False
            ).exclude(sender=request.user).count(),
        })
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_messages(request, conversation_id):
    messages = Message.objects.filter(
        conversation_id=conversation_id
    ).order_by('created_at')
    data = [{
        'id': m.id,
        'content': m.content,
        'sender_id': m.sender.id,
        'sender_name': m.sender.get_full_name(),
        'is_read': m.is_read,
        'created_at': str(m.created_at),
        'file': m.file.url if m.file else None,
    } for m in messages]
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_conversation(request):
    other_user_id = request.data.get('user_id')
    try:
        other_user = User.objects.get(id=other_user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)

    existing = Conversation.objects.filter(
        participants=request.user
    ).filter(
        participants=other_user
    ).first()

    if existing:
        return Response({'id': existing.id})

    conv = Conversation.objects.create()
    conv.participants.add(request.user, other_user)
    return Response({'id': conv.id})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_users(request):
    users = User.objects.exclude(id=request.user.id)
    data = [{
        'id': u.id,
        'name': u.get_full_name() or u.email,
        'email': u.email,
        'is_online': getattr(u, 'is_online', False),
    } for u in users]
    return Response(data)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ai_chat(request):
    user_message = request.data.get('message', '').strip()

    if not user_message:
        return Response({'error': 'Message cannot be empty'}, status=400)

    try:
        response = req.post(
            'https://openrouter.ai/api/v1/chat/completions',
            headers={
                'Authorization': f'Bearer {settings.OPENROUTER_API_KEY}',
                'Content-Type': 'application/json',
                'HTTP-Referer': 'http://localhost:8000',
                'X-Title': 'SmartConnect',
            },
            json={
                'model': 'openrouter/auto',
                'messages': [
                    {'role': 'system', 'content': SYSTEM_PROMPT},
                    {'role': 'user', 'content': user_message},
                ],
                'max_tokens': 300,
            },
            timeout=30
        )

        print(f'🤖 OpenRouter status: {response.status_code}')
        print(f'🤖 OpenRouter body: {response.text[:200]}')

        if response.status_code == 200:
            result = response.json()
            reply = result['choices'][0]['message']['content'].strip()
            return Response({'reply': reply, 'status': 'success'})
        else:
            return Response({
                'reply': f'AI error: {response.status_code}. Please try again.',
                'status': 'error'
            })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({'error': str(e)}, status=500)