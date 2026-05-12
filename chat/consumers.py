import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from .models import Conversation, Message

User = get_user_model()

class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'

        # ✅ Get user from token in query string
        from urllib.parse import parse_qs
        query_string = self.scope.get('query_string', b'').decode()
        params = parse_qs(query_string)
        token = params.get('token', [None])[0]

        if token:
            from rest_framework_simplejwt.tokens import AccessToken
            from django.contrib.auth import get_user_model
            User = get_user_model()
            try:
                access_token = AccessToken(token)
                user_id = access_token['user_id']
                self.scope['user'] = await database_sync_to_async(
                    User.objects.get
                )(id=user_id)
            except Exception as e:
                print(f'❌ Token auth failed: {e}')
                await self.close()
                return
        else:
            await self.close()
            return

        # ✅ Join the conversation group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

        # ✅ Mark user as online
        await self.update_online_status(True)

        # ✅ Notify others this user is online
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'user_status',
                'user_id': self.scope['user'].id,
                'is_online': True,
            }
        )

    async def disconnect(self, close_code):
        # ✅ Mark user as offline
        await self.update_online_status(False)

        # ✅ Notify others this user is offline
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'user_status',
                'user_id': self.scope['user'].id,
                'is_online': False,
            }
        )

        # ✅ Leave the group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type', 'message')

        if message_type == 'message':
            # ✅ Save message to database
            message = await self.save_message(data['content'])

            # ✅ Broadcast to everyone in the conversation
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'message_id': message.id,
                    'content': message.content,
                    'sender_id': self.scope['user'].id,
                    'sender_name': self.scope['user'].get_full_name(),
                    'created_at': str(message.created_at),
                    'is_read': False,
                }
            )

        elif message_type == 'read':
            # ✅ Mark messages as read
            await self.mark_messages_read()

            # ✅ Notify sender their message was read
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'messages_read',
                    'reader_id': self.scope['user'].id,
                }
            )

        elif message_type == 'typing':
            # ✅ Broadcast typing indicator
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'typing_indicator',
                    'user_id': self.scope['user'].id,
                    'is_typing': data.get('is_typing', False),
                }
            )

    # ── Event Handlers ──

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message',
            'message_id': event['message_id'],
            'content': event['content'],
            'sender_id': event['sender_id'],
            'sender_name': event['sender_name'],
            'created_at': event['created_at'],
            'is_read': event['is_read'],
        }))

    async def user_status(self, event):
        await self.send(text_data=json.dumps({
            'type': 'status',
            'user_id': event['user_id'],
            'is_online': event['is_online'],
        }))

    async def messages_read(self, event):
        await self.send(text_data=json.dumps({
            'type': 'read',
            'reader_id': event['reader_id'],
        }))

    async def typing_indicator(self, event):
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'user_id': event['user_id'],
            'is_typing': event['is_typing'],
        }))

    # ── Database Helpers ──

    @database_sync_to_async
    def save_message(self, content):
        conversation = Conversation.objects.get(id=self.conversation_id)
        return Message.objects.create(
            conversation=conversation,
            sender=self.scope['user'],
            content=content,
        )

    @database_sync_to_async
    def mark_messages_read(self):
        Message.objects.filter(
            conversation_id=self.conversation_id,
            is_read=False,
        ).exclude(
            sender=self.scope['user']
        ).update(is_read=True)

    @database_sync_to_async
    def update_online_status(self, status):
        User.objects.filter(
            id=self.scope['user'].id
        ).update(is_online=status)