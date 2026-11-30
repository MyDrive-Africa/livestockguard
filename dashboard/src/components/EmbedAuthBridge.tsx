/**
 * @file EmbedAuthBridge.tsx
 * @description Hands the mobile app's sign-in over to the embedded dashboard map,
 * so a user on the mobile web build does not sign in a second time.
 *
 * Only active in embed mode. Asks the parent window for its token with
 * `postMessage`, accepts the reply only from the mobile web origin, stores the
 * token in the auth store and opens the map. Renders nothing.
 *
 * @see utils/embed.ts — embed flag, allowed parent origin, message types
 */
import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '@/stores/authStore';
import {
  isEmbedded, EMBED_PARENT_ORIGIN, AUTH_REQUEST_TYPE, AUTH_RESPONSE_TYPE,
} from '@/utils/embed';

export function EmbedAuthBridge() {
  const navigate = useNavigate();

  useEffect(() => {
    if (!isEmbedded()) return;

    const onMessage = (event: MessageEvent) => {
      if (event.origin !== EMBED_PARENT_ORIGIN || event.source !== window.parent) return;
      const data = event.data as { type?: string; token?: unknown } | null;
      if (data?.type !== AUTH_RESPONSE_TYPE || typeof data.token !== 'string' || !data.token) return;

      const { token } = useAuthStore.getState();
      if (token !== data.token) {
        // The mobile app holds only an access token; when it expires the
        // dashboard falls back to its own sign-in page.
        useAuthStore.setState({
          token: data.token,
          refreshToken: null,
          user: { id: '', email: '', fullName: '', role: 'user' },
        });
      }
      if (window.location.pathname === '/login') navigate('/map', { replace: true });
    };

    window.addEventListener('message', onMessage);
    window.parent.postMessage({ type: AUTH_REQUEST_TYPE }, EMBED_PARENT_ORIGIN);
    return () => window.removeEventListener('message', onMessage);
  }, [navigate]);

  return null;
}
