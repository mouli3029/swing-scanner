// Centralized HTTP transport for the read-only dashboard and scanner jobs.
export const apiBase = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '');
export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem('kite_session'),
    key = sessionStorage.getItem('desk_key');
  const response = await fetch(apiBase + '/api' + path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
      ...(key ? { 'X-Desk-Key': key } : {}),
      ...options.headers,
    },
  });
  let data: unknown;
  try {
    data = await response.json();
  } catch {
    throw new Error('The server returned an unreadable response.');
  }
  if (!response.ok)
    throw new Error(
      typeof data === 'object' &&
        data !== null &&
        'detail' in data &&
        typeof data.detail === 'string'
        ? data.detail
        : 'Request failed.',
    );
  // The endpoint contracts are maintained in types.ts; this is the JSON boundary.
  return data as T;
}
