/**
 * @file embed.ts
 * @description Embed mode: the dashboard map shown inside the mobile app's web
 * build (an iframe on the Map tab). Opened as `/map?embed=1&farm=<farm_id>`.
 *
 * In embed mode the layout hides the sidebar and simulation banner, the map
 * opens on the farm passed by the app, and sign-in is handed over from the app
 * with `postMessage` so the user does not sign in twice.
 *
 * The flag is kept in sessionStorage so it survives the redirect to /login and
 * back, and is scoped to the one browser tab/iframe.
 */

const EMBED_KEY = 'lg-embed';
const EMBED_FARM_KEY = 'lg-embed-farm';

/** Origin of the mobile web app (Expo web, dev only) allowed to hand over its sign-in. */
export const EMBED_PARENT_ORIGIN = 'http://localhost:8082';

/** Message the embedded dashboard sends to ask the parent app for its token. */
export const AUTH_REQUEST_TYPE = 'lg-auth-request';
/** Message the parent app sends back: `{ type, token }`. */
export const AUTH_RESPONSE_TYPE = 'lg-auth';

function readParams(): void {
  const params = new URLSearchParams(window.location.search);
  if (params.get('embed') === '1') {
    sessionStorage.setItem(EMBED_KEY, '1');
    const farm = params.get('farm');
    if (farm) sessionStorage.setItem(EMBED_FARM_KEY, farm);
  }
}

readParams();

/** True when the dashboard is running inside the mobile app's map frame. */
export function isEmbedded(): boolean {
  return sessionStorage.getItem(EMBED_KEY) === '1' && window.parent !== window;
}

/** Farm the parent app asked the map to open on, if any. */
export function embedFarmId(): string | null {
  return isEmbedded() ? sessionStorage.getItem(EMBED_FARM_KEY) : null;
}
