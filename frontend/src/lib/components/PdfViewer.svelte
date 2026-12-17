<script lang="ts">
  import { onMount } from 'svelte';
  import type { PDFDocumentLoadingTask, PDFDocumentProxy, RenderTask } from 'pdfjs-dist';
  import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

  interface Props {
    fileUrl: string;
    filename: string;
    initialPage: number;
    onClose: () => void;
  }

  let { fileUrl, filename, initialPage, onClose }: Props = $props();

  let dialog: HTMLDivElement;
  let canvas: HTMLCanvasElement;
  let pdfjsLibrary: typeof import('pdfjs-dist') | null = null;
  let pdfDocument: PDFDocumentProxy | null = null;
  let renderTask: RenderTask | null = null;
  let pageNumber = $state(1);
  let pageCount = $state(0);
  let loading = $state(true);
  let error = $state<string | null>(null);

  onMount(() => {
    let disposed = false;
    const controller = new AbortController();
    let loadingTask: PDFDocumentLoadingTask | null = null;

    async function loadPdf(): Promise<void> {
      try {
        pageNumber = Math.max(1, initialPage);
        const response = await fetch(fileUrl, {
          credentials: 'same-origin',
          signal: controller.signal,
        });
        if (!response.ok) throw new Error('PDF-Anfrage fehlgeschlagen.');

        const data = new Uint8Array(await response.arrayBuffer());
        pdfjsLibrary = await import('pdfjs-dist');
        pdfjsLibrary.GlobalWorkerOptions.workerSrc = workerUrl;
        loadingTask = pdfjsLibrary.getDocument({ data });
        pdfDocument = await loadingTask.promise;
        if (disposed) return;

        pageCount = pdfDocument.numPages;
        if (pageCount < 1) throw new Error('Das PDF enthält keine Seiten.');
        pageNumber = Math.max(1, Math.min(initialPage, pageCount));
        await renderPage();
      } catch {
        if (!disposed) error = 'Die PDF-Datei konnte nicht geladen werden.';
      } finally {
        if (!disposed) loading = false;
      }
    }

    dialog.focus();
    void loadPdf();

    return () => {
      disposed = true;
      controller.abort();
      renderTask?.cancel();
      if (loadingTask) {
        void loadingTask.destroy().catch((cause: unknown) => {
          console.error('PDF-Viewer konnte Ressourcen nicht freigeben.', cause);
        });
      }
    };
  });

  async function renderPage(): Promise<void> {
    const pdfjs = pdfjsLibrary;
    if (!pdfjs || !pdfDocument || !canvas) return;

    renderTask?.cancel();
    const pdfPage = await pdfDocument.getPage(pageNumber);
    const unitViewport = pdfPage.getViewport({ scale: 1 });
    const availableWidth = canvas.parentElement?.clientWidth ?? 0;
    const scale =
      availableWidth > 0 ? Math.min(1.5, availableWidth / unitViewport.width) : 1;
    const viewport = pdfPage.getViewport({ scale });
    const outputScale = window.devicePixelRatio || 1;

    canvas.width = Math.floor(viewport.width * outputScale);
    canvas.height = Math.floor(viewport.height * outputScale);
    canvas.style.width = `${Math.floor(viewport.width)}px`;
    canvas.style.height = `${Math.floor(viewport.height)}px`;

    const context = canvas.getContext('2d');
    if (!context) throw new Error('Canvas-Kontext ist nicht verfügbar.');

    const task = pdfPage.render({
      canvas,
      canvasContext: context,
      viewport,
      transform: outputScale === 1 ? undefined : [outputScale, 0, 0, outputScale, 0, 0],
    });
    renderTask = task;
    try {
      await task.promise;
    } catch (cause) {
      if (!(cause instanceof pdfjs.RenderingCancelledException)) throw cause;
    } finally {
      if (renderTask === task) renderTask = null;
    }
  }

  async function changePage(delta: number): Promise<void> {
    const nextPage = Math.max(1, Math.min(pageNumber + delta, pageCount));
    if (nextPage === pageNumber) return;

    pageNumber = nextPage;
    error = null;
    try {
      await renderPage();
    } catch {
      error = 'Diese PDF-Seite konnte nicht angezeigt werden.';
    }
  }

  function handleKeydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      event.preventDefault();
      onClose();
    }
  }
</script>

<div
  bind:this={dialog}
  class="fixed inset-0 z-50 flex flex-col bg-white"
  role="dialog"
  aria-modal="true"
  aria-labelledby="pdf-viewer-title"
  tabindex="-1"
  onkeydown={handleKeydown}
>
  <header class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-3 py-2">
    <div class="min-w-0">
      <h2 id="pdf-viewer-title" class="truncate font-medium">{filename}</h2>
      <p class="text-sm text-slate-600">
        Seite {pageNumber} von {pageCount || '…'}
      </p>
    </div>
    <div class="flex items-center gap-2">
      <button
        type="button"
        class="rounded border border-slate-300 px-3 py-2 text-sm disabled:opacity-50"
        aria-label="Vorherige Seite"
        disabled={loading || pageNumber <= 1}
        onclick={() => void changePage(-1)}
      >
        Zurück
      </button>
      <button
        type="button"
        class="rounded border border-slate-300 px-3 py-2 text-sm disabled:opacity-50"
        aria-label="Nächste Seite"
        disabled={loading || pageNumber >= pageCount}
        onclick={() => void changePage(1)}
      >
        Weiter
      </button>
      <button
        type="button"
        class="rounded bg-slate-900 px-3 py-2 text-sm text-white"
        aria-label="PDF-Ansicht schließen"
        onclick={onClose}
      >
        Schließen
      </button>
    </div>
  </header>

  {#if loading}
    <p role="status" class="p-4 text-sm text-slate-600">PDF wird geladen …</p>
  {/if}
  {#if error}
    <p role="alert" class="m-4 rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>
  {/if}
  <div class="min-h-0 flex-1 overflow-auto bg-slate-100 p-2">
    <div
      class="mx-auto w-full max-w-5xl"
      role="img"
      aria-label={`PDF-Seite ${pageNumber} von ${pageCount}`}
    >
      <canvas bind:this={canvas} class="mx-auto h-auto max-w-full bg-white shadow"></canvas>
    </div>
  </div>
</div>
