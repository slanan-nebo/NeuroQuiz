import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

class RoomConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_code = self.scope["url_route"]["kwargs"]["code"]
        self.room_group_name = f"room_{self.room_code}"

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    # Receive message from WebSocket
    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')

        if message_type == 'answer':
            await self.save_answer(data)
        elif message_type == 'next_question':
            await self.send_next_question(data.get('question_index', 0))

    async def game_start(self, event):
        await self.send(text_data=json.dumps({
            'type': 'game_start'
        }))

    async def send_next_question(self, question_index):
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'next_question',
                'question_index': question_index
            }
        )

    async def next_question(self, event):
        await self.send(text_data=json.dumps({
            'type': 'next_question',
            'question_index': event['question_index']
        }))

    @database_sync_to_async
    def save_answer(self, data):
        from apps.game.models import GameSession, PlayerAnswer
        from apps.quiz.models import Answer

        user = self.scope["user"]
        if user.is_anonymous:
            return

        answer_id = data.get("answer_id")
        if not answer_id:
            return

        try:
            answer = Answer.objects.get(pk=answer_id)
            session = GameSession.objects.get(
                user=user,
                room__code=self.room_code
            )

            PlayerAnswer.objects.get_or_create(
                session=session,
                question=answer.question,
                defaults={
                    'answer': answer,
                    'is_correct': answer.is_correct
                }
            )

            # Update score
            if answer.is_correct:
                session.score += 100
                session.save()

        except (Answer.DoesNotExist, GameSession.DoesNotExist):
            pass