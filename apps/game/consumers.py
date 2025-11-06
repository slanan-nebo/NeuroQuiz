import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

logger = logging.getLogger(__name__)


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
        logger.info(f"WebSocket connected for room {self.room_code}")

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        logger.info(f"WebSocket disconnected for room {self.room_code}")

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            logger.info(f"Received message: {data}")

            if message_type == 'answer':
                await self.save_answer(data)
            elif message_type == 'next_question':
                await self.send_next_question(data.get('question_index', 0))
            elif message_type == 'timer_sync':
                # Handle timer synchronization if needed
                pass

        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
        except Exception as e:
            logger.error(f"Error processing message: {e}")

    async def game_start(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'game_start'
            }))
        except Exception as e:
            logger.error(f"Error sending game_start: {e}")

    async def send_next_question(self, question_index):
        try:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'next_question',
                    'question_index': question_index
                }
            )
        except Exception as e:
            logger.error(f"Error sending next question: {e}")

    async def next_question(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'next_question',
                'question_index': event['question_index']
            }))
        except Exception as e:
            logger.error(f"Error in next_question: {e}")

    @database_sync_to_async
    def save_answer(self, data):
        from apps.game.models import GameSession, PlayerAnswer
        from apps.quiz.models import Answer

        user = self.scope["user"]
        if user.is_anonymous:
            logger.warning("Anonymous user tried to save answer")
            return

        answer_id = data.get("answer_id")
        if not answer_id:
            logger.warning("No answer_id provided")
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
                logger.info(f"User {user.username} scored +100 in room {self.room_code}")

        except (Answer.DoesNotExist, GameSession.DoesNotExist) as e:
            logger.error(f"Error saving answer: {e}")