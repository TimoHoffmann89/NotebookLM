import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App.svelte';
import * as authApi from './lib/api/auth';
import { ApiError } from './lib/api/client';
import { auth } from './lib/stores/auth.svelte';

vi.mock('./lib/api/auth');

beforeEach(() => {
  vi.resetAllMocks();
  auth.user = null;
  auth.loading = true;
});

describe('App auth gate', () => {
  it('shows the login form when not signed in', async () => {
    vi.mocked(authApi.me).mockRejectedValue(new ApiError(401, 'Nicht angemeldet.'));

    render(App);

    expect(await screen.findByRole('heading', { name: 'Anmelden' })).toBeTruthy();
    expect(screen.queryByText('Abmelden')).toBeNull();
  });

  it('switches between login and registration', async () => {
    vi.mocked(authApi.me).mockRejectedValue(new ApiError(401, 'Nicht angemeldet.'));
    render(App);

    await fireEvent.click(await screen.findByRole('button', { name: 'Noch kein Konto? Registrieren' }));

    expect(screen.getByRole('heading', { name: 'Konto erstellen' })).toBeTruthy();
  });

  it('shows the app and signs out when a session exists', async () => {
    vi.mocked(authApi.me).mockResolvedValue({ id: '1', username: 'alice' });
    vi.mocked(authApi.logout).mockResolvedValue(undefined);

    render(App);
    await fireEvent.click(await screen.findByRole('button', { name: 'Abmelden' }));

    expect(await screen.findByRole('heading', { name: 'Anmelden' })).toBeTruthy();
  });
});
