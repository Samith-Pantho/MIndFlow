import { create } from 'zustand';

interface WebSocketState {
  isConnected: boolean;
  messages: any[];
  error: string | null;
  connect: () => void;
  sendMessage: (msg: string) => void;
}

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8001/ws';

export const useWebSocketService = create<WebSocketState>((set, get) => {
  let socket: WebSocket | null = null;
  let reconnectTimeout: any = null;

  const connect = () => {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
      return;
    }

    console.log(`[WebSocket] Connecting to ${WS_URL}...`);
    socket = new WebSocket(WS_URL);

    socket.onopen = () => {
      console.log('✅ [WebSocket] Connected');
      set({ isConnected: true, error: null });
      if (reconnectTimeout) {
        clearTimeout(reconnectTimeout);
        reconnectTimeout = null;
      }
    };

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('[WebSocket] Message received:', data);
        set((state) => ({ messages: [...state.messages, data] }));
      } catch (err) {
        console.error('[WebSocket] Failed to parse message:', event.data);
      }
    };

    socket.onerror = (event) => {
      console.error('❌ [WebSocket] Error:', event);
      set({ error: 'WebSocket connection error' });
    };

    socket.onclose = (event) => {
      console.log(`❌ [WebSocket] Disconnected (Code: ${event.code})`);
      set({ isConnected: false });
      
      // Auto-reconnect with exponential backoff
      if (!reconnectTimeout) {
        console.log('[WebSocket] Reconnecting in 5 seconds...');
        reconnectTimeout = setTimeout(() => {
          reconnectTimeout = null;
          connect();
        }, 5000);
      }
    };
  };

  const sendMessage = (msg: string) => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(msg);
    } else {
      console.warn('[WebSocket] Cannot send message, socket not open');
    }
  };

  return {
    isConnected: false,
    messages: [],
    error: null,
    connect,
    sendMessage,
  };
});
