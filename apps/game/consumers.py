from apps.game.models import Room

import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone


class RoomConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_code = self.scope["url_route"]["kwargs"]["code"]
        self.room_group_name = f"room_{self.room_code}"

        # Принимаем соединение
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

        # Отправляем текущее состояние комнаты
        room_state = await self.get_room_state()
        await self.send_room_state(room_state)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')

        if message_type == 'answer':
            await self.save_answer(data)
        elif message_type == 'next_question':
            await self.move_to_next_question()
        elif message_type == 'start_question':
            await self.start_question(data.get('question_index', 0))
        elif message_type == 'show_results':
            await self.show_question_results()
        elif message_type == 'player_joined':
            await self.broadcast_player_list()

    @database_sync_to_async
    def get_room_state(self):
        from .models import Room, RoomState
        room = Room.objects.get(code=self.room_code)
        room_state, created = RoomState.objects.get_or_create(room=room)
        return {
            'current_question_index': room_state.current_question_index,
            'current_state': room_state.current_state,
            'remaining_time': room_state.get_remaining_time(),
            'total_questions': room.quiz.questions.count()
        }

    async def send_room_state(self, room_state):
        await self.send(text_data=json.dumps({
            'type': 'room_state',
            'room_state': room_state
        }))

    async def broadcast_room_state(self):
        room_state = await self.get_room_state()
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'room_state_update',
                'room_state': room_state
            }
        )

    async def room_state_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'room_state_update',
            'room_state': event['room_state']
        }))

    async def start_question(self, question_index):
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'question_started',
                'question_index': question_index
            }
        )

    async def question_started(self, event):
        await self.send(text_data=json.dumps({
            'type': 'question_started',
            'question_index': event['question_index']
        }))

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

    async def question_results(self, event):
        await self.send(text_data=json.dumps({
            'type': 'question_results',
            'results': event['results']
        }))

        @database_sync_to_async
        def save_answer(self, data):
            from .models import GameSession, PlayerAnswer, Room, RoomState
            from apps.quiz.models import Answer

            user = self.scope["user"]
            if user.is_anonymous:
                return

            answer_id = data.get("answer_id")
            response_time = data.get("response_time", 0)

            try:
                answer = Answer.objects.get(pk=answer_id)
                room = Room.objects.get(code=self.room_code)
                room_state = RoomState.objects.get(room=room)

                session = GameSession.objects.get(
                    user=user,
                    room=room
                )

                # Проверяем, не отвечал ли уже игрок
                existing_answer = PlayerAnswer.objects.filter(
                    session=session,
                    question=answer.question
                ).first()

                if existing_answer:
                    return  # Уже ответил

                # Рассчитываем бонусы
                question = answer.question
                time_limit = question.time_limit
                speed_bonus = max(0, int((1 - response_time / time_limit) * 50))  # до 50 очков за скорость

                # Бонус за серию
                last_answers = PlayerAnswer.objects.filter(
                    session=session,
                    created_at__lt=timezone.now()  # Теперь timezone доступен
                ).order_by('-created_at')[:3]

                streak = 0
                for last_answer in last_answers:
                    if last_answer.is_correct:
                        streak += 1
                    else:
                        break

                streak_bonus = streak * 25  # 25 очков за каждый правильный ответ в серии

                # Сохраняем ответ
                player_answer = PlayerAnswer.objects.create(
                    session=session,
                    question=answer.question,
                    answer=answer,
                    is_correct=answer.is_correct,
                    response_time=response_time,
                    speed_bonus=speed_bonus if answer.is_correct else 0,
                    streak_bonus=streak_bonus if answer.is_correct else 0
                )

                # Обновляем общий счет
                session.score += player_answer.total_score
                session.save()

                # Уведомляем о новом ответе (для ведущего)
                await self.channel_layer.group_send(  # Добавляем await
                    self.room_group_name,
                    {
                        'type': 'player_answered',
                        'player': user.username,
                        'is_correct': answer.is_correct,
                        'total_score': player_answer.total_score
                    }
                )

            except Exception as e:
                print(f"Error saving answer: {e}")
    async def player_answered(self, event):
        await self.send(text_data=json.dumps({
            'type': 'player_answered',
            'player': event['player'],
            'is_correct': event['is_correct'],
            'total_score': event['total_score']
        }))

    @database_sync_to_async
    def calculate_question_results(self):
        from .models import Room, RoomState, PlayerAnswer
        from apps.quiz.models import Question

        room = Room.objects.get(code=self.room_code)
        room_state = RoomState.objects.get(room=room)
        current_question = room.quiz.questions.all()[room_state.current_question_index]

        # Собираем статистику по вопросу
        answers = PlayerAnswer.objects.filter(
            question=current_question,
            session__room=room
        )

        correct_answers = answers.filter(is_correct=True)
        incorrect_answers = answers.filter(is_correct=False)

        return {
            'question_id': current_question.id,
            'correct_answer': current_question.answers.filter(is_correct=True).first().text,
            'total_players': answers.count(),
            'correct_count': correct_answers.count(),
            'incorrect_count': incorrect_answers.count(),
            'leaderboard': await self.get_current_leaderboard()
        }

    @database_sync_to_async
    def get_current_leaderboard(self):
        from .models import GameSession
        room = Room.objects.get(code=self.room_code)
        sessions = GameSession.objects.filter(room=room).order_by('-score')[:10]

        return [
            {
                'username': session.user.username,
                'score': session.score
            }
            for session in sessions
        ]