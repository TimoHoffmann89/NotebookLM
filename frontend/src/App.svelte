<script lang="ts">
  import AuthGate from './lib/components/AuthGate.svelte';
  import NotebookList from './lib/components/NotebookList.svelte';
  import { auth } from './lib/stores/auth.svelte';

  let logoutError = $state<string | null>(null);

  async function logout(): Promise<void> {
    logoutError = null;
    try {
      await auth.logout();
    } catch (cause) {
      logoutError =
        cause instanceof Error ? cause.message : 'Abmelden fehlgeschlagen. Bitte versuche es erneut.';
    }
  }
</script>

<AuthGate>
  <header class="flex items-center justify-between border-b border-slate-200 px-4 py-3">
    <span class="font-semibold">NotebookLM</span>
    <div class="flex items-center gap-3 text-sm">
      <span>{auth.user?.username}</span>
      <button
        type="button"
        class="rounded border border-slate-300 px-3 py-1"
        onclick={logout}
      >
        Abmelden
      </button>
    </div>
  </header>
  {#if logoutError}
    <p role="alert" class="mx-4 mt-3 rounded bg-red-50 p-3 text-sm text-red-800">
      {logoutError}
    </p>
  {/if}
  <main>
    <NotebookList />
  </main>
</AuthGate>

<footer class="px-4 py-6 text-center text-sm text-slate-500">
  <a
    href="https://github.com/TimoHoffmann89/NotebookLM/tree/develop"
    target="_blank"
    rel="noopener noreferrer"
    class="underline"
  >
    Quellcode (AGPL-3.0)
  </a>
</footer>
