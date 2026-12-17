<script lang="ts">
  import AuthGate from './lib/components/AuthGate.svelte';
  import { auth } from './lib/stores/auth.svelte';
</script>

<AuthGate>
  <header class="flex items-center justify-between border-b border-slate-200 px-4 py-3">
    <span class="font-semibold">NotebookLM</span>
    <div class="flex items-center gap-3 text-sm">
      <span>{auth.user?.username}</span>
      <button
        type="button"
        class="rounded border border-slate-300 px-3 py-1"
        onclick={() => auth.logout().catch(() => {})}
      >
        Abmelden
      </button>
    </div>
  </header>
  <main class="p-4">
    <p class="text-slate-600">Hier erscheinen bald deine Notebooks.</p>
  </main>
</AuthGate>
