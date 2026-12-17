<script lang="ts">
  import { auth } from '../stores/auth.svelte';
  import { validatePassword, validateUsername } from '../validation';

  let { mode, onswitch }: { mode: 'login' | 'register'; onswitch: () => void } = $props();

  let username = $state('');
  let password = $state('');
  let error = $state<string | null>(null);
  let busy = $state(false);

  const isRegister = $derived(mode === 'register');

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    error = isRegister ? (validateUsername(username) ?? validatePassword(password)) : null;
    if (error) return;

    busy = true;
    try {
      if (isRegister) await auth.register(username, password);
      else await auth.login(username, password);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Etwas ist schiefgelaufen. Bitte versuche es erneut.';
    } finally {
      busy = false;
    }
  }
</script>

<main class="flex min-h-dvh items-center justify-center p-4">
  <form class="w-full max-w-sm space-y-4" onsubmit={submit}>
    <h1 class="text-2xl font-semibold">{isRegister ? 'Konto erstellen' : 'Anmelden'}</h1>

    <div class="space-y-1">
      <label class="block text-sm font-medium" for="auth-username">Benutzername</label>
      <input
        id="auth-username"
        class="w-full rounded border border-slate-300 px-3 py-2 text-base"
        bind:value={username}
        required
        autocomplete="username"
        autocapitalize="none"
        spellcheck="false"
      />
    </div>

    <div class="space-y-1">
      <label class="block text-sm font-medium" for="auth-password">Passwort</label>
      <input
        id="auth-password"
        type="password"
        class="w-full rounded border border-slate-300 px-3 py-2 text-base"
        bind:value={password}
        required
        autocomplete={isRegister ? 'new-password' : 'current-password'}
      />
      {#if isRegister}
        <p class="text-xs text-slate-600">Mindestens 10 Zeichen.</p>
      {/if}
    </div>

    {#if error}
      <p role="alert" class="text-sm text-red-700">{error}</p>
    {/if}

    <button
      type="submit"
      class="w-full rounded bg-slate-900 px-3 py-2 text-base font-medium text-white disabled:opacity-50"
      disabled={busy}
    >
      {isRegister ? 'Registrieren' : 'Anmelden'}
    </button>

    <button type="button" class="w-full text-sm text-slate-700 underline" onclick={onswitch}>
      {isRegister ? 'Schon ein Konto? Anmelden' : 'Noch kein Konto? Registrieren'}
    </button>
  </form>
</main>
