import { request } from './client';

export interface User {
  id: string;
  username: string;
}

export const register = (username: string, password: string) =>
  request<User>('/auth/register', { method: 'POST', body: { username, password } });

export const login = (username: string, password: string) =>
  request<User>('/auth/login', { method: 'POST', body: { username, password } });

export const logout = () => request<void>('/auth/logout', { method: 'POST' });

export const me = () => request<User>('/auth/me');
