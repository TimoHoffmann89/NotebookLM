import * as authApi from '../api/auth';
import { ApiError } from '../api/client';

export class AuthStore {
  user = $state<authApi.User | null>(null);
  loading = $state(true);

  async init(): Promise<void> {
    try {
      this.user = await authApi.me();
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      this.user = null;
    } finally {
      this.loading = false;
    }
  }

  async login(username: string, password: string): Promise<void> {
    this.user = await authApi.login(username, password);
  }

  async register(username: string, password: string): Promise<void> {
    this.user = await authApi.register(username, password);
  }

  async logout(): Promise<void> {
    try {
      await authApi.logout();
    } finally {
      this.user = null;
    }
  }
}

export const auth = new AuthStore();
