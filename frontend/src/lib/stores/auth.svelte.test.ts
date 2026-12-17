import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/auth';
import { ApiError } from '../api/client';
import { AuthStore } from './auth.svelte';

vi.mock('../api/auth');

const alice = { id: '1', username: 'alice' };

beforeEach(() => vi.resetAllMocks());

describe('AuthStore', () => {
  it('init stores the current user', async () => {
    vi.mocked(authApi.me).mockResolvedValue(alice);
    const store = new AuthStore();

    await store.init();

    expect(store.user).toEqual(alice);
    expect(store.loading).toBe(false);
  });

  it('init treats 401 as anonymous', async () => {
    vi.mocked(authApi.me).mockRejectedValue(new ApiError(401, 'Nicht angemeldet.'));
    const store = new AuthStore();

    await store.init();

    expect(store.user).toBeNull();
    expect(store.loading).toBe(false);
  });

  it('login sets the user and propagates errors without setting one', async () => {
    const store = new AuthStore();
    vi.mocked(authApi.login).mockResolvedValueOnce(alice);
    await store.login('alice', 'a-long-password');
    expect(store.user).toEqual(alice);

    const other = new AuthStore();
    vi.mocked(authApi.login).mockRejectedValueOnce(new ApiError(401, 'falsch'));
    await expect(other.login('alice', 'x')).rejects.toThrow('falsch');
    expect(other.user).toBeNull();
  });

  it('logout clears the user even if the request fails', async () => {
    vi.mocked(authApi.me).mockResolvedValue(alice);
    const store = new AuthStore();
    await store.init();
    vi.mocked(authApi.logout).mockRejectedValue(new ApiError(0, 'offline'));

    await expect(store.logout()).rejects.toThrow('offline');

    expect(store.user).toBeNull();
  });
});
