import { fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as notebookApi from '../api/notebooks';
import NotebookSources from './NotebookSources.svelte';

vi.mock('../api/notebooks');

const notebook: notebookApi.Notebook = {
  id: 'notebook-1',
  title: 'Research',
  created_at: '2026-12-17T12:00:00Z',
  updated_at: '2026-12-17T12:00:00Z',
};

const source: notebookApi.Source = {
  id: 'source-1',
  filename: 'research.pdf',
  size_bytes: 4096,
  page_count: 2,
  status: 'ready',
  error_message: null,
  created_at: '2026-12-17T12:00:00Z',
};

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(notebookApi.listSources).mockResolvedValue([]);
});

afterEach(() => {
  vi.useRealTimers();
});

describe('NotebookSources', () => {
  it('uploads a PDF and lists the processed source', async () => {
    vi.mocked(notebookApi.uploadSource).mockResolvedValue(source);
    vi.mocked(notebookApi.listSources)
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([source]);
    render(NotebookSources, { props: { notebook } });

    const file = new File(['%PDF-1.7'], 'research.pdf', { type: 'application/pdf' });
    await fireEvent.change(screen.getByLabelText('PDF auswählen'), {
      target: { files: [file] },
    });

    expect(notebookApi.uploadSource).toHaveBeenCalledWith('notebook-1', file);
    expect(await screen.findByText('research.pdf')).toBeTruthy();
    expect(screen.getByText('0.0 MB · 2 Seiten · bereit')).toBeTruthy();
  });

  it('shows upload errors to the user', async () => {
    vi.mocked(notebookApi.uploadSource).mockRejectedValue(new Error('Datei ist kein PDF.'));
    render(NotebookSources, { props: { notebook } });

    const file = new File(['bad'], 'research.pdf', { type: 'application/pdf' });
    await fireEvent.change(screen.getByLabelText('PDF auswählen'), {
      target: { files: [file] },
    });

    expect((await screen.findByRole('alert')).textContent).toContain('Datei ist kein PDF.');
  });

  it('offers the in-app PDF viewer for a processed source', async () => {
    vi.mocked(notebookApi.listSources).mockResolvedValue([source]);
    render(NotebookSources, { props: { notebook } });

    expect(await screen.findByRole('button', { name: 'PDF öffnen' })).toBeTruthy();
    expect(screen.queryByRole('link', { name: 'PDF öffnen' })).toBeNull();
  });

  it('refreshes a processing source until it becomes ready', async () => {
    vi.useFakeTimers();
    const processingSource = { ...source, page_count: null, status: 'processing' as const };
    vi.mocked(notebookApi.uploadSource).mockResolvedValue(processingSource);
    vi.mocked(notebookApi.listSources)
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([processingSource])
      .mockResolvedValueOnce([source]);
    render(NotebookSources, { props: { notebook } });

    const file = new File(['%PDF-1.7'], 'research.pdf', { type: 'application/pdf' });
    await fireEvent.change(screen.getByLabelText('PDF auswählen'), {
      target: { files: [file] },
    });

    expect(screen.getByText('0.0 MB · Wird verarbeitet …')).toBeTruthy();
    await vi.advanceTimersByTimeAsync(2000);

    expect(await screen.findByText('0.0 MB · 2 Seiten · bereit')).toBeTruthy();
    expect(notebookApi.listSources).toHaveBeenCalledTimes(3);
  });
});
