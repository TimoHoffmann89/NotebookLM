import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as notebookApi from '../api/notebooks';
import NotebookList from './NotebookList.svelte';

vi.mock('../api/notebooks');

const notebook: notebookApi.Notebook = {
  id: 'notebook-1',
  title: 'Research',
  created_at: '2026-12-17T12:00:00Z',
  updated_at: '2026-12-17T12:00:00Z',
};

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(notebookApi.listNotebooks).mockResolvedValue([]);
  vi.mocked(notebookApi.listSources).mockResolvedValue([]);
});

describe('NotebookList', () => {
  it('creates a notebook and displays it', async () => {
    vi.mocked(notebookApi.createNotebook).mockResolvedValue(notebook);
    render(NotebookList);

    await screen.findByText('Noch keine Notebooks');
    await fireEvent.input(screen.getByLabelText('Name des neuen Notebooks'), {
      target: { value: 'Research' },
    });
    await fireEvent.click(screen.getByRole('button', { name: 'Notebook erstellen' }));

    expect(notebookApi.createNotebook).toHaveBeenCalledWith('Research');
    expect(await screen.findByRole('heading', { name: 'Research' })).toBeTruthy();
  });

  it('renames a notebook', async () => {
    vi.mocked(notebookApi.listNotebooks).mockResolvedValue([notebook]);
    vi.mocked(notebookApi.renameNotebook).mockResolvedValue({ ...notebook, title: 'New title' });
    render(NotebookList);

    await fireEvent.click(await screen.findByRole('button', { name: 'Notebook Research umbenennen' }));
    await fireEvent.input(screen.getByLabelText('Neuer Titel für Research'), {
      target: { value: 'New title' },
    });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));

    expect(notebookApi.renameNotebook).toHaveBeenCalledWith('notebook-1', 'New title');
    expect(await screen.findByRole('heading', { name: 'New title' })).toBeTruthy();
  });

  it('deletes a notebook after confirmation', async () => {
    vi.stubGlobal('confirm', vi.fn(() => true));
    vi.mocked(notebookApi.listNotebooks).mockResolvedValue([notebook]);
    vi.mocked(notebookApi.deleteNotebook).mockResolvedValue(undefined);
    render(NotebookList);

    await fireEvent.click(await screen.findByRole('button', { name: 'Notebook Research löschen' }));

    expect(notebookApi.deleteNotebook).toHaveBeenCalledWith('notebook-1');
    expect(await screen.findByText('Noch keine Notebooks')).toBeTruthy();
    vi.unstubAllGlobals();
  });
});
