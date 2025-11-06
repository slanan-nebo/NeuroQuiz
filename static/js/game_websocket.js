// static/js/game_websocket.js - ИСПРАВЛЕННАЯ ВЕРСИЯ

class GameWebSocket {
    constructor(roomCode, questionIndex, totalQuestions, timeLimit, isCreator, liveQuestionUrl, roomLobbyUrl) {
        this.roomCode = roomCode;
        this.questionIndex = questionIndex;
        this.totalQuestions = totalQuestions;
        this.timeLimit = timeLimit;
        this.isCreator = isCreator;
        this.liveQuestionUrl = liveQuestionUrl;
        this.roomLobbyUrl = roomLobbyUrl;

        this.timeLeft = timeLimit;
        this.timerElement = document.getElementById('question-timer');
        this.timerInterval = null;
        this.socket = null;

        this.init();
    }

    init() {
        this.setupWebSocket();
        this.startTimer();
        this.setupEventListeners();
    }

    setupWebSocket() {
        const wsScheme = window.location.protocol === "https:" ? "wss" : "ws";
        const wsPath = wsScheme + '://' + window.location.host + '/ws/room/' + this.roomCode + '/';

        this.socket = new WebSocket(wsPath);

        this.socket.onopen = (e) => {
            console.log("WebSocket connection established");
        };

        this.socket.onmessage = (e) => {
            const data = JSON.parse(e.data);
            this.handleWebSocketMessage(data);
        };

        this.socket.onclose = (e) => {
            console.log("WebSocket connection closed");
            this.stopTimer();
        };

        this.socket.onerror = (e) => {
            console.error("WebSocket error:", e);
        };
    }

    handleWebSocketMessage(data) {
        console.log("WebSocket message received:", data);

        if (data.type === 'game_start') {
            window.location.href = this.liveQuestionUrl.replace('0', '0');
        } else if (data.type === 'next_question') {
            const nextUrl = this.liveQuestionUrl.replace('0', data.question_index.toString());
            window.location.href = nextUrl;
        }
    }

    startTimer() {
        console.log("Starting timer with timeLeft:", this.timeLeft);
        this.updateTimerDisplay();
        this.timerInterval = setInterval(() => {
            this.timeLeft--;
            this.updateTimerDisplay();

            if (this.timeLeft <= 0) {
                this.stopTimer();
                if (this.isCreator) {
                    this.advanceToNextQuestion();
                }
            }
        }, 1000);
    }

    stopTimer() {
        if (this.timerInterval) {
            clearInterval(this.timerInterval);
            this.timerInterval = null;
        }
    }

    updateTimerDisplay() {
        if (!this.timerElement) {
            console.error("Timer element not found!");
            return;
        }

        const minutes = Math.floor(this.timeLeft / 60);
        const seconds = this.timeLeft % 60;
        this.timerElement.textContent =
            `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;

        if (this.timeLeft <= 10) {
            this.timerElement.style.color = '#dc3545';
            this.timerElement.style.fontWeight = 'bold';
        } else {
            this.timerElement.style.color = '';
            this.timerElement.style.fontWeight = '';
        }
    }

    advanceToNextQuestion() {
        console.log("Advancing to next question, current index:", this.questionIndex);
        if (this.questionIndex < this.totalQuestions - 1) {
            const nextIndex = this.questionIndex + 1;
            if (this.socket && this.socket.readyState === WebSocket.OPEN) {
                this.socket.send(JSON.stringify({
                    type: 'next_question',
                    question_index: nextIndex
                }));
            }
            // Redirect creator immediately
            const nextUrl = this.liveQuestionUrl.replace('0', nextIndex.toString());
            window.location.href = nextUrl;
        } else {
            // Game finished, go to lobby
            window.location.href = this.roomLobbyUrl;
        }
    }

    sendAnswer(answerId) {
        if (this.socket && this.socket.readyState === WebSocket.OPEN) {
            this.socket.send(JSON.stringify({
                type: 'answer',
                answer_id: answerId
            }));

            this.disableAnswerButtons();
        }
    }

    disableAnswerButtons() {
        document.querySelectorAll('.answer-btn').forEach(btn => {
            btn.disabled = true;
            btn.style.opacity = '0.6';
            btn.style.cursor = 'not-allowed';
        });
    }

    manualNextQuestion() {
        if (this.isCreator) {
            console.log("Manual next question triggered by creator");
            this.stopTimer();
            this.advanceToNextQuestion();
        }
    }
}

// Глобальные функции для вызова из HTML
let gameSocketInstance = null;

function initializeGame(roomCode, questionIndex, totalQuestions, timeLimit, isCreator, liveQuestionUrl, roomLobbyUrl) {
    gameSocketInstance = new GameWebSocket(
        roomCode, questionIndex, totalQuestions, timeLimit, isCreator,
        liveQuestionUrl, roomLobbyUrl
    );
}

function sendAnswer(answerId) {
    if (gameSocketInstance) {
        gameSocketInstance.sendAnswer(answerId);
    }
}

function manualNextQuestion() {
    if (gameSocketInstance) {
        gameSocketInstance.manualNextQuestion();
    }
}