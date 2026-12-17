<script lang="ts">
  import { onMount } from 'svelte';
  import * as notebookApi from '../api/notebooks';
  import PdfViewer from './PdfViewer.svelte';

  let { notebook }: { notebook: notebookApi.Notebook } = $props();

  let sources = $state<notebookApi.Source[]>([]);
  let loading = $state(true);
  let uploading = $state(false);
  let error = $state<string | null>(null);
  let activeSource = $state<notebookApi.Source | null>(null);
  let hasLoadedSources = false;
  let pollingTimer: ReturnType<typeof setTimeout> | null = null;

  onMount(() => {
    void loadSources();
    return () => {
      if (pollingTimer !== null) clearTimeout(pollingTimer);
    };
  });

  async function loadSources(): Promise<void> {
    if (!hasLoadedSources) loading = true;
    error = null;
    try {
      sources = await notebookApi.listSources(notebook.id);
      hasLoadedSources = true;
    } catch (cause) {
      error = errorMessage(cause);
    } finally {
      loading = false;
      scheduleProcessingPoll();
    }
  }

  function scheduleProcessingPoll(): void {
    if (pollingTimer !== null) clearTimeout(pollingTimer);
    pollingTimer = null;
    if (!sources.some((source) => source.status === 'pending' || source.status === 'processing')) {
      return;
    }

    pollingTimer = setTimeout(() => {
      pollingTimer = null;
      void loadSources();
    }, 2000);
  }

  async function uploadFile(event: Event): Promise<void> {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;

    error = null;
    uploading = true;
    try {
      await notebookApi.uploadSource(notebook.id, file);
      await loadSources();
    } catch (cause) {
      error = errorMessage(cause);
    } finally {
      uploading = false;
      input.value = '';
    }
  }

  async function removeSource(source: notebookApi.Source): Promise<void> {
    if (!confirm(`Quelle „${source.filename}“ wirklich löschen?`)) return;
    error = null;
    try {
      await notebookApi.deleteSource(notebook.id, source.id);
      sources = sources.filter((item) => item.id !== source.id);
      scheduleProcessingPoll();
    } catch (cause) {
      error = errorMessage(cause);
    }
  }

  function errorMessage(cause: unknown): string {
    return cause instanceof Error ? cause.message : 'Die Quellen konnten nicht geladen werden.';
  }

  function formatSize(bytes: number): string {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function statusLabel(source: notebookApi.Source): string {
    if (source.status === 'ready') return `${source.page_count} Seiten · bereit`;
    if (source.status === 'failed') return source.error_message ?? 'Verarbeitung fehlgeschlagen';
    return source.status === 'pending' ? 'Wartet auf Verarbeitung …' : 'Wird verarbeitet …';
  }
</script>

<section class="mt-4 space-y-4 border-t border-slate-200 pt-4">
  <div>
    <h3 class="font-medium">PDF-Quellen</h3>
    <p class="text-sm text-slate-600">PDF, höchstens 25 MB und 500 Seiten.</p>
  </div>

  <label class="inline-flex cursor-pointer items-center rounded border border-slate-300 px-3 py-2 text-sm">
    {uploading ? 'PDF wird hochgeladen …' : 'PDF auswählen'}
    <input
      class="sr-only"
      type="file"
      accept="application/pdf,.pdf"
      disabled={uploading}
      onchange={uploadFile}
    />
  </label>

  {#if error}
    <p role="alert" class="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>
  {/if}

  {#if loading}
    <p role="status" class="text-sm text-slate-600">Quellen werden geladen …</p>
  {:else if sources.length === 0}
    <p class="text-sm text-slate-600">Noch keine PDFs in diesem Notebook.</p>
  {:else}
    <ul class="space-y-2">
      {#each sources as source (source.id)}
        <li class="flex flex-col gap-2 rounded border border-slate-200 p-3 sm:flex-row sm:items-center sm:justify-between">
          <div class="min-w-0">
            <p class="truncate font-medium">{source.filename}</p>
            <p class="text-sm text-slate-600">{formatSize(source.size_bytes)} · {statusLabel(source)}</p>
          </div>
          <div class="flex shrink-0 gap-2">
            {#if source.status === 'ready'}
              <button
                type="button"
                class="rounded border border-slate-300 px-3 py-2 text-sm"
                onclick={() => (activeSource = source)}
              >
                PDF öffnen
              </button>
            {/if}
            <button
              type="button"
              class="rounded border border-red-300 px-3 py-2 text-sm text-red-700"
              aria-label={`Quelle ${source.filename} löschen`}
              onclick={() => removeSource(source)}
            >
              Löschen
            </button>
          </div>
        </li>
      {/each}
    </ul>
  {/if}
</section>

{#if activeSource}
  <PdfViewer
    fileUrl={notebookApi.sourceFileUrl(notebook.id, activeSource.id)}
    filename={activeSource.filename}
    initialPage={1}
    onClose={() => (activeSource = null)}
  />
{/if}
