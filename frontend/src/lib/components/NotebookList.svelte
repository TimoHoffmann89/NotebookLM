<script lang="ts">
  import { onMount } from 'svelte';
  import * as notebookApi from '../api/notebooks';
  import NotebookChat from './NotebookChat.svelte';
  import NotebookSources from './NotebookSources.svelte';

  let notebooks = $state<notebookApi.Notebook[]>([]);
  let title = $state('');
  let loading = $state(true);
  let saving = $state(false);
  let editingId = $state<string | null>(null);
  let editingTitle = $state('');
  let selectedNotebookId = $state<string | null>(null);
  let selectedChatNotebookId = $state<string | null>(null);
  let error = $state<string | null>(null);

  onMount(() => {
    void loadNotebooks();
  });

  async function loadNotebooks(): Promise<void> {
    loading = true;
    error = null;
    try {
      notebooks = await notebookApi.listNotebooks();
    } catch (cause) {
      error = errorMessage(cause);
    } finally {
      loading = false;
    }
  }

  async function createNotebook(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    error = null;
    saving = true;
    try {
      const notebook = await notebookApi.createNotebook(title);
      notebooks = [notebook, ...notebooks];
      selectedNotebookId = notebook.id;
      title = '';
    } catch (cause) {
      error = errorMessage(cause);
    } finally {
      saving = false;
    }
  }

  function startRename(notebook: notebookApi.Notebook): void {
    editingId = notebook.id;
    editingTitle = notebook.title;
    error = null;
  }

  async function saveRename(event: SubmitEvent, id: string): Promise<void> {
    event.preventDefault();
    error = null;
    saving = true;
    try {
      const updated = await notebookApi.renameNotebook(id, editingTitle);
      notebooks = notebooks.map((notebook) => (notebook.id === id ? updated : notebook));
      editingId = null;
    } catch (cause) {
      error = errorMessage(cause);
    } finally {
      saving = false;
    }
  }

  async function removeNotebook(notebook: notebookApi.Notebook): Promise<void> {
    if (!confirm(`Notebook „${notebook.title}“ wirklich löschen?`)) return;
    error = null;
    try {
      await notebookApi.deleteNotebook(notebook.id);
      notebooks = notebooks.filter((item) => item.id !== notebook.id);
      if (selectedNotebookId === notebook.id) selectedNotebookId = null;
      if (selectedChatNotebookId === notebook.id) selectedChatNotebookId = null;
    } catch (cause) {
      error = errorMessage(cause);
    }
  }

  function errorMessage(cause: unknown): string {
    return cause instanceof Error ? cause.message : 'Das Notebook konnte nicht geladen werden.';
  }
</script>

<section class="mx-auto max-w-3xl space-y-6 p-4 sm:p-6">
  <div>
    <h1 class="text-2xl font-semibold">Deine Notebooks</h1>
    <p class="mt-1 text-slate-600">Erstelle ein Notebook für deine Quellen und Fragen.</p>
  </div>

  <form class="flex flex-col gap-3 sm:flex-row" onsubmit={createNotebook}>
    <label class="sr-only" for="notebook-title">Name des neuen Notebooks</label>
    <input
      id="notebook-title"
      class="min-w-0 flex-1 rounded border border-slate-300 px-3 py-2 text-base"
      bind:value={title}
      maxlength="120"
      placeholder="Name des Notebooks"
      required
    />
    <button
      type="submit"
      class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50"
      disabled={saving}
    >
      Notebook erstellen
    </button>
  </form>

  {#if error}
    <p role="alert" class="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>
  {/if}

  {#if loading}
    <p role="status" class="text-slate-600">Notebooks werden geladen …</p>
  {:else if notebooks.length === 0}
    <div class="rounded-lg border border-dashed border-slate-300 p-8 text-center">
      <p class="font-medium">Noch keine Notebooks</p>
      <p class="mt-1 text-sm text-slate-600">Erstelle dein erstes Notebook oben.</p>
    </div>
  {:else}
    <ul class="space-y-3">
      {#each notebooks as notebook (notebook.id)}
        <li class="rounded-lg border border-slate-200 p-4">
          {#if editingId === notebook.id}
            <form class="flex flex-col gap-3 sm:flex-row" onsubmit={(event) => saveRename(event, notebook.id)}>
              <label class="sr-only" for={`rename-${notebook.id}`}>Neuer Titel für {notebook.title}</label>
              <input
                id={`rename-${notebook.id}`}
                class="min-w-0 flex-1 rounded border border-slate-300 px-3 py-2"
                bind:value={editingTitle}
                maxlength="120"
                required
              />
              <button
                type="submit"
                class="rounded bg-slate-900 px-3 py-2 text-white disabled:opacity-50"
                disabled={saving}
              >
                Speichern
              </button>
              <button
                type="button"
                class="rounded border border-slate-300 px-3 py-2"
                onclick={() => (editingId = null)}
              >
                Abbrechen
              </button>
            </form>
          {:else}
            <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div class="min-w-0">
                <h2 class="truncate text-lg font-medium">{notebook.title}</h2>
                <p class="text-sm text-slate-500">
                  Erstellt am {new Date(notebook.created_at).toLocaleDateString('de-DE')}
                </p>
              </div>
              <div class="flex gap-2">
                <button
                  type="button"
                  class="rounded border border-slate-300 px-3 py-2 text-sm"
                  aria-expanded={selectedChatNotebookId === notebook.id}
                  onclick={() =>
                    (selectedChatNotebookId =
                      selectedChatNotebookId === notebook.id ? null : notebook.id)}
                >
                  {selectedChatNotebookId === notebook.id ? 'Chat schließen' : 'Chat öffnen'}
                </button>
                <button
                  type="button"
                  class="rounded border border-slate-300 px-3 py-2 text-sm"
                  aria-expanded={selectedNotebookId === notebook.id}
                  onclick={() =>
                    (selectedNotebookId =
                      selectedNotebookId === notebook.id ? null : notebook.id)}
                >
                  {selectedNotebookId === notebook.id ? 'Quellen schließen' : 'Quellen anzeigen'}
                </button>
                <button
                  type="button"
                  class="rounded border border-slate-300 px-3 py-2 text-sm"
                  aria-label={`Notebook ${notebook.title} umbenennen`}
                  onclick={() => startRename(notebook)}
                >
                  Umbenennen
                </button>
                <button
                  type="button"
                  class="rounded border border-red-300 px-3 py-2 text-sm text-red-700"
                  aria-label={`Notebook ${notebook.title} löschen`}
                  onclick={() => removeNotebook(notebook)}
                >
                  Löschen
                </button>
              </div>
            </div>
          {/if}
          {#if selectedNotebookId === notebook.id && editingId !== notebook.id}
            <NotebookSources {notebook} />
          {/if}
          {#if selectedChatNotebookId === notebook.id && editingId !== notebook.id}
            <NotebookChat {notebook} />
          {/if}
        </li>
      {/each}
    </ul>
  {/if}
</section>
