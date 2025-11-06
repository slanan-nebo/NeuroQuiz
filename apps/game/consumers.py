import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

logger = logging.getLogger(__name__)


class RoomConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        try:
            self.room_code = self.scope["url_route"]["kwargs"]["code"]
            self.room_group_name = f"room_{self.room_code}"

            # Проверяем аутентификацию
            if self.scope["user"].is_anonymous:
                await self.close(code=4001)
                return

            # Проверяем существование комнаты и что пользователь является участником
            room_accessible = await self.check_room_accessible()
            if not room_accessible:
                await self.close(code=4004)
                return

            # Принимаем соединение
            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )
            await self.accept()

            logger.info(f"WebSocket connected for room {self.room_code}, user {self.scope['user'].username}")

            # Немедленно отправляем текущее состояние комнаты
            room_state = await self.get_room_state()
            await self.send_room_state(room_state)

        except Exception as e:
            logger.error(f"Error in WebSocket connect: {e}")
            await self.close(code=4000)

    @database_sync_to_async
    def check_room_accessible(self):
        """Проверяет, что комната существует и пользователь является участником"""
        from .models import Room, GameSession
        try:
            room = Room.objects.get(code=self.room_code, is_active=True)
            # Проверяем, что пользователь является участником комнаты
            user = self.scope["user"]
            return GameSession.objects.filter(user=user, room=room).exists()
        except Room.DoesNotExist:
            logger.error(f"Room {self.room_code} does not exist")
            return False
    async def disconnect(self, close_code):
        logger.info(f"WebSocket disconnected for room {self.room_code}, close code: {close_code}")
        try:
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )
        except Exception as e:
            logger.error(f"Error in WebSocket disconnect: {e}")

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get('type')

            logger.info(f"Received message type: {message_type} from user {self.scope['user'].username}")

            if message_type == 'answer':
                await self.save_answer(data)
            elif message_type == 'get_room_state':
                room_state = await self.get_room_state()
                await self.send_room_state(room_state)
            elif message_type == 'player_joined':
                await self.broadcast_player_list()
            else:
                logger.warning(f"Unknown message type: {message_type} from user {self.scope['user'].username}")

        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
        except Exception as e:
            logger.error(f"Error in WebSocket receive: {e}")

    @database_sync_to_async
    def check_room_exists(self):
        from .models import Room
        try:
            room = Room.objects.get(code=self.room_code)
            return True
        except Room.DoesNotExist:
            logger.error(f"Room {self.room_code} does not exist")
            return False

    @database_sync_to_async
    def get_room_state(self):
        from .models import Room, RoomState
        try:
            room = Room.objects.get(code=self.room_code)
            room_state, created = RoomState.objects.get_or_create(room=room)
            return {
                'current_question_index': room_state.current_question_index,
                'current_state': room_state.current_state,
                'remaining_time': room_state.get_remaining_time(),
                'total_questions': room.quiz.questions.count()
            }
        except Exception as e:
            logger.error(f"Error getting room state: {e}")
            return {}

    async def send_room_state(self, room_state):
        try:
            await self.send(text_data=json.dumps({
                'type': 'room_state',
                'room_state': room_state
            }))
        except Exception as e:
            logger.error(f"Error sending room state: {e}")

    async def broadcast_room_state(self):
        try:
            room_state = await self.get_room_state()
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'room_state_update',
                    'room_state': room_state
                }
            )
        except Exception as e:
            logger.error(f"Error broadcasting room state: {e}")

    async def room_state_update(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'room_state_update',
                'room_state': event['room_state']
            }))
        except Exception as e:
            logger.error(f"Error in room_state_update: {e}")

    async def question_started(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'question_started',
                'question_index': event['question_index']
            }))
        except Exception as e:
            logger.error(f"Error in question_started: {e}")

    async def question_results(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'question_results',
                'results': event['results']
            }))
        except Exception as e:
            logger.error(f"Error in question_results: {e}")

    async def game_started(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'game_started',
                'question_index': event['question_index']
            }))
        except Exception as e:
            logger.error(f"Error in game_started: {e}")

    async def game_finished(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'game_finished'
            }))
        except Exception as e:
            logger.error(f"Error in game_finished: {e}")

    @database_sync_to_async
    def save_answer(self, data):
        from .models import GameSession, PlayerAnswer, Room, RoomState
        from apps.quiz.models import Answer
        from apps.leaderboard.models import GlobalLeaderboard, RoomLeaderboard

        user = self.scope["user"]
        if user.is_anonymous:
            return

        answer_id = data.get("answer_id")
        response_time = data.get("response_time", 0)

        try:
            answer = Answer.objects.get(pk=answer_id)
            room = Room.objects.get(code=self.room_code)
            room_state = RoomState.objects.get(room=room)

            # Получаем или создаем игровую сессию
            session, created = GameSession.objects.get_or_create(
                user=user,
                room=room,
                defaults={'quiz': room.quiz, 'created_at': timezone.now()}
            )

            # Проверяем, не отвечал ли уже игрок на этот вопрос
            existing_answer = PlayerAnswer.objects.filter(
                session=session,
                question=answer.question
            ).first()

            if existing_answer:
                logger.info(f"User {user.username} already answered question {answer.question.id}")
                return

            # Рассчитываем бонусы
            question = answer.question
            time_limit = question.time_limit
            speed_bonus = max(0, int((1 - min(response_time, time_limit) / time_limit) * 50))

            # Бонус за серию правильных ответов
            last_answers = PlayerAnswer.objects.filter(
                session=session
            ).order_by('-created_at')[:3]

            streak = 0
            for last_answer in last_answers:
                if last_answer.is_correct:
                    streak += 1
                else:
                    break

            streak_bonus = streak * 25 if answer.is_correct else 0

            # Базовые очки за правильный ответ
            base_score = 100 if answer.is_correct else 0

            # Сохраняем ответ
            player_answer = PlayerAnswer.objects.create(
                session=session,
                question=answer.question,
                answer=answer,
                is_correct=answer.is_correct,
                response_time=response_time,
                speed_bonus=speed_bonus,
                streak_bonus=streak_bonus
            )

            # Обновляем общий счет сессии
            session.score += player_answer.total_score
            session.save()

            # Обновляем комнатный лидерборд
            room_leaderboard, created = RoomLeaderboard.objects.update_or_create(
                user=user,
                room=room,
                defaults={'score': session.score}
            )

            # Обновляем глобальный лидерборд для этого квиза
            # Сначала получаем общий счет пользователя по этому квизу (все сессии)
            total_quiz_score = GameSession.objects.filter(
                user=user,
                quiz=room.quiz,
                room__isnull=True  # Только индивидуальные прохождения
            ).aggregate(total_score=models.Sum('score'))['total_score'] or 0

            # Добавляем очки из комнатной игры
            total_quiz_score += session.score

            global_leaderboard, created = GlobalLeaderboard.objects.update_or_create(
                user=user,
                quiz=room.quiz,
                defaults={'score': total_quiz_score}
            )

            logger.info(
                f"User {user.username} answered question {question.id}, correct: {answer.is_correct}, score: {player_answer.total_score}")

            # Уведомляем о новом ответе
            async def send_player_answered():
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'player_answered',
                        'player': user.username,
                        'is_correct': answer.is_correct,
                        'total_score': player_answer.total_score,
                        'session_score': session.score
                    }
                )

            import asyncio
            asyncio.create_task(send_player_answered())

        except Exception as e:
            logger.error(f"Error saving answer: {e}")
            import traceback
            logger.error(traceback.format_exc())
    async def player_answered(self, event):
        try:
            await self.send(text_data=json.dumps({
                'type': 'player_answered',
                'player': event['player'],
                'is_correct': event['is_correct'],
                'total_score': event['total_score']
            }))
        except Exception as e:
            logger.error(f"Error in player_answered: {e}")

    async def broadcast_player_list(self):
        # Логика обновления списка игроков
        pass

    async def start_question(self, question_index):
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'question_started',
                'question_index': question_index
            }
        )

    async def show_question_results(self):
        # Рассчитываем результаты вопроса
        results = await self.calculate_question_results()
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'question_results',
                'results': results
            }
        )

    def get_current_leaderboard_sync(self, room):
        from .models import GameSession
        sessions = GameSession.objects.filter(room=room).order_by('-score')[:10]

        return [
            {
                'username': session.user.username,
                'score': session.score
            }
            for session in sessions
        ]

    async def move_to_next_question(self):
        # Логика перехода к следующему вопросу
        pass

    @database_sync_to_async
    def calculate_question_results(self):
        from .models import Room, RoomState, PlayerAnswer
        from apps.quiz.models import Question

        room = Room.objects.get(code=self.room_code)
        room_state = RoomState.objects.get(room=room)

        if room_state.current_question_index >= room.quiz.questions.count():
            return {}

        current_question = room.quiz.questions.all()[room_state.current_question_index]

        # Собираем статистику по вопросу
        answers = PlayerAnswer.objects.filter(
            question=current_question,
            session__room=room
        )

        correct_answers = answers.filter(is_correct=True)
        incorrect_answers = answers.filter(is_correct=False)

        correct_answer_obj = current_question.answers.filter(is_correct=True).first()

        # Получаем текущий лидерборд
        leaderboard = self.get_current_leaderboard_sync(room)

        return {
            'question_id': current_question.id,
            'correct_answer': correct_answer_obj.text if correct_answer_obj else "Не указан",
            'total_players': answers.count(),
            'correct_count': correct_answers.count(),
            'incorrect_count': incorrect_answers.count(),
            'leaderboard': leaderboard
        }
