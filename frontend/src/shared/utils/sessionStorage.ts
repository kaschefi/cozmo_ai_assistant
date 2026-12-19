export const TAB_ACTIVE_SESSION_KEY = 'moka_tab_active_session_id';

/**
 * Clears the active tab session ID so navigating back to /chat starts a fresh conversation.
 */
export function clearTabActiveSession(): void {
  try {
    sessionStorage.removeItem(TAB_ACTIVE_SESSION_KEY);
  } catch {
    // Ignore storage access errors in restricted privacy contexts
  }
}
