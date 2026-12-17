import { fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import PdfViewer from './PdfViewer.svelte';

const pdfjs = vi.hoisted(() => {
  const renderTask = { promise: Promise.resolve(), cancel: vi.fn() };
  const page = {
    getViewport: vi.fn(({ scale }: { scale: number }) => ({
      width: 600 * scale,
      height: 800 * scale,
    })),
    render: vi.fn(() => renderTask),
  };
  const document = {
    numPages: 3,
    getPage: vi.fn(async () => page),
    destroy: vi.fn(async () => undefined),
  };
  const loadingTask = {
    promise: Promise.resolve(document),
    destroy: vi.fn(async () => undefined),
  };

  return {
    document,
    getDocument: vi.fn(() => loadingTask),
    loadingTask,
    page,
    renderTask,
  };
});

vi.mock('pdfjs-dist', () => ({
  getDocument: pdfjs.getDocument,
  GlobalWorkerOptions: { workerSrc: '' },
  RenderingCancelledException: class RenderingCancelledException extends Error {},
}));

vi.mock('pdfjs-dist/build/pdf.worker.min.mjs?url', () => ({ default: 'pdf.worker.min.mjs' }));

const fetchMock = vi.fn();

beforeEach(() => {
  vi.clearAllMocks();
  pdfjs.page.getViewport.mockImplementation(({ scale }) => ({
    width: 600 * scale,
    height: 800 * scale,
  }));
  pdfjs.page.render.mockReturnValue(pdfjs.renderTask);
  pdfjs.document.getPage.mockResolvedValue(pdfjs.page);
  pdfjs.getDocument.mockReturnValue(pdfjs.loadingTask);
  pdfjs.loadingTask.promise = Promise.resolve(pdfjs.document);
  fetchMock.mockResolvedValue({
    ok: true,
    arrayBuffer: async () => new ArrayBuffer(8),
  });
  vi.stubGlobal('fetch', fetchMock);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(
    {} as CanvasRenderingContext2D,
  );
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('PdfViewer', () => {
  it('loads the authorized PDF at the requested page and supports navigation', async () => {
    const onClose = vi.fn();
    render(PdfViewer, {
      props: {
        fileUrl: '/api/notebooks/notebook-1/sources/source-1/file',
        filename: 'research.pdf',
        initialPage: 2,
        onClose,
      },
    });

    expect(await screen.findByText('Seite 2 von 3')).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/notebooks/notebook-1/sources/source-1/file',
      expect.objectContaining({ credentials: 'same-origin' }),
    );
    expect(pdfjs.document.getPage).toHaveBeenCalledWith(2);

    await fireEvent.click(screen.getByRole('button', { name: 'Nächste Seite' }));

    expect(await screen.findByText('Seite 3 von 3')).toBeTruthy();
    expect(pdfjs.document.getPage).toHaveBeenLastCalledWith(3);

    await fireEvent.click(screen.getByRole('button', { name: 'PDF-Ansicht schließen' }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it('displays a user-friendly error when the source cannot be loaded', async () => {
    fetchMock.mockResolvedValueOnce({ ok: false });
    render(PdfViewer, {
      props: {
        fileUrl: '/api/notebooks/notebook-1/sources/source-1/file',
        filename: 'research.pdf',
        initialPage: 1,
        onClose: vi.fn(),
      },
    });

    expect((await screen.findByRole('alert')).textContent).toContain(
      'Die PDF-Datei konnte nicht geladen werden.',
    );
  });
});
