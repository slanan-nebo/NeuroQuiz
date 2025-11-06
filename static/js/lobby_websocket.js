// static/js/lobby_websocket.js

class LobbyWebSocket {
    constructor(roomCode, roomLobbyUrl) {
        this.roomCode = roomCode;
        this.roomLobbyUrl = roomLobbyUrl;
        this.socket = null;
        this.init();
    }

    init() {
        this.setupWebSocket();
        this.setupAutoRefresh();
    }

    setupWebSocket() {
        const wsScheme = window.location.protocol === "https:" ? "wss" : "ws";
        const wsPath = wsScheme + '://' + window.location.host + '/ws/room/' + this.roomCode + '/';

        this.socket = new WebSocket(wsPath);

        this.socket.onopen = (e) => {
            console.log("Lobby WebSocket connected");
        };

        this.socket.onmessage = (e) => {
            const data = JSON.parse(e.data);
            if (data.type === 'game_start') {
                window.location.href = this.roomLobbyUrl.replace('lobby', 'live/0');
            }
        };

        this.socket.onclose = (e) => {
            console.log("Lobby WebSocket disconnected");
        };
    }

    setupAutoRefresh() {
        // Auto-refresh every 5 seconds to see new players
        setInterval(() => {
            window.location.reload();
        }, 5000);
    }
}

// Initialize lobby WebSocket
function initializeLobby(roomCode, roomLobbyUrl) {
    new LobbyWebSocket(roomCode, roomLobbyUrl);
}