// import { StrictMode } from 'react'
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.tsx";
import { useWebSocketService } from "./services/websocketService";

// Initialize WebSocket connection automatically
useWebSocketService.getState().connect();

createRoot(document.getElementById("root")!).render(
  // <StrictMode>
  <App />
  // </StrictMode>,
);
