export async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const send = () => fetch('/api' + path, { ...init, credentials: 'same-origin', headers: { ...(init.body instanceof Blob ? {} : {'Content-Type': 'application/json'}), ...init.headers } });
  let response = await send();
  if (response.status === 401) {
    const problem = await response.clone().json().catch(() => ({}));
    if (problem.detail === 'session_required') {
      await fetch('/api/session', {credentials: 'same-origin'});
      response = await send();
    }
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(errorMessage(error.detail, response.status));
  }
  return response;
}
export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> { return (await request(path, init)).json(); }
export const json = (method: string, data: unknown = {}) => ({method, body: JSON.stringify(data)});
import {errorMessage} from './errors.mjs';
