class QuizTimer {
    constructor(duration, displayElement, onComplete) {
        this.duration = duration;
        this.display = displayElement;
        this.onComplete = onComplete;
        this.timer = null;
        this.remaining = duration;
    }

    start() {
        this.updateDisplay();
        this.timer = setInterval(() => {
            this.remaining--;
            this.updateDisplay();

            if (this.remaining <= 0) {
                this.stop();
                if (this.onComplete) {
                    this.onComplete();
                }
            }
        }, 1000);
    }

    stop() {
        if (this.timer) {
            clearInterval(this.timer);
            this.timer = null;
        }
    }

    updateDisplay() {
        const minutes = Math.floor(this.remaining / 60);
        const seconds = this.remaining % 60;
        this.display.textContent =
            `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;

        // Change color when time is running out
        if (this.remaining <= 10) {
            this.display.style.color = '#dc3545';
            this.display.style.fontWeight = 'bold';
        }
    }

    reset(newDuration = null) {
        this.stop();
        if (newDuration !== null) {
            this.duration = newDuration;
        }
        this.remaining = this.duration;
        this.updateDisplay();
        this.display.style.color = '';
        this.display.style.fontWeight = '';
    }
}

// Auto-initialize timers on page load
document.addEventListener('DOMContentLoaded', function() {
    const timerElements = document.querySelectorAll('.timer');

    timerElements.forEach(timerElement => {
        const duration = parseInt(timerElement.dataset.duration) || 30;
        const timer = new QuizTimer(duration, timerElement, function() {
            // Auto-submit form when time runs out
            const form = timerElement.closest('form');
            if (form) {
                form.submit();
            }
        });

        timer.start();
    });
});

// WebSocket timer for live questions
class LiveTimer extends QuizTimer {
    constructor(duration, displayElement, onComplete, websocket) {
        super(duration, displayElement, onComplete);
        this.websocket = websocket;
    }

    start() {
        super.start();

        // Sync with server every 10 seconds
        this.syncInterval = setInterval(() => {
            if (this.websocket && this.websocket.readyState === WebSocket.OPEN) {
                this.websocket.send(JSON.stringify({
                    type: 'timer_sync',
                    remaining: this.remaining
                }));
            }
        }, 10000);
    }

    stop() {
        super.stop();
        if (this.syncInterval) {
            clearInterval(this.syncInterval);
        }
    }
}