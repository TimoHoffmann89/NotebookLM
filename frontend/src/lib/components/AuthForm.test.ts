import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/auth';
import { ApiError } from '../api/client';
import { auth } from '../stores/auth.svelte';
import AuthForm from './AuthForm.svelte';

vi.mock('../api/auth');

async function fill(username: string, password: string) {
  await fireEvent.input(screen.getByLabelText('Benutzername'), { target: { value: username } });
  await fireEvent.input(screen.getByLabelText('Passwort'), { target: { value: password } });
}

beforeEach(() => {
  vi.resetAllMocks();
  auth.user = null;
});

describe('AuthForm (login)', () => {
  it('logs in with the entered credentials', async () => {
    vi.mocked(authApi.login).mockResolvedValue({ id: '1', username: 'alice' });
    render(AuthForm, { mode: 'login', onswitch: () => {} });

    await fill('alice', 'a-long-password');
    await fireEvent.click(screen.getByRole('button', { name: 'Anmelden' }));

    expect(authApi.login).toHaveBeenCalledWith('alice', 'a-long-password');
    await vi.waitFor(() => expect(auth.user?.username).toBe('alice'));
  });

  it('shows the server error message', async () => {
    vi.mocked(authApi.login).mockRejectedValue(
      new ApiError(401, 'Benutzername oder Passwort ist falsch.'),
    );
    render(AuthForm, { mode: 'login', onswitch: () => {} });

    await fill('alice', 'wrong');
    await fireEvent.click(screen.getByRole('button', { name: 'Anmelden' }));

    expect((await screen.findByRole('alert')).textContent).toContain(
      'Benutzername oder Passwort ist falsch.',
    );
  });
});

describe('AuthForm (register)', () => {
  it('rejects a too short password without calling the API', async () => {
    render(AuthForm, { mode: 'register', onswitch: () => {} });

    await fill('alice', 'short');
    await fireEvent.click(screen.getByRole('button', { name: 'Registrieren' }));

    expect((await screen.findByRole('alert')).textContent).toContain('10 bis 128 Zeichen');
    expect(authApi.register).not.toHaveBeenCalled();
  });

  it('registers and shows the conflict message for a taken username', async () => {
    vi.mocked(authApi.register).mockRejectedValue(
      new ApiError(409, 'Dieser Benutzername ist bereits vergeben.'),
    );
    render(AuthForm, { mode: 'register', onswitch: () => {} });

    await fill('alice', 'a-long-password');
    await fireEvent.click(screen.getByRole('button', { name: 'Registrieren' }));

    expect((await screen.findByRole('alert')).textContent).toContain('bereits vergeben');
    expect(auth.user).toBeNull();
  });
});
