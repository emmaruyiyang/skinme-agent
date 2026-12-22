/**
 * API Configuration
 * Centralized configuration for API endpoints
 */

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8080';

export const API_ENDPOINTS = {
    // Authentication
    REGISTER: `${API_BASE_URL}/auth/register`,
    LOGIN: `${API_BASE_URL}/auth/login`,
    CHECK_EMAIL: `${API_BASE_URL}/auth/check-email`,

    // Chat
    CHAT: `${API_BASE_URL}/chat`,
    CHAT_STREAM: `${API_BASE_URL}/chat/stream`,

    // Session
    SESSION_HISTORY: (sessionId: string) => `${API_BASE_URL}/session/${sessionId}/history`,
    CLEAR_SESSION: (sessionId: string) => `${API_BASE_URL}/session/${sessionId}`,

    // Image Analysis
    ANALYZE_IMAGES: `${API_BASE_URL}/analyze-images`,
};
