import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as notebookApi from '../api/notebooks';
import NotebookChat from './NotebookChat.svelte';

vi.mock('../api/notebooks');

const notebook: notebookApi.Notebook = {
  id: 'notebook-1',
  title: 'Research',
  created_at: '2026-12-17T12:00:00Z',
  updated_at: '2026-12-17T12:00:00Z',
};

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(notebookApi.listChatMessages).mockResolvedValue([]);
});

describe('NotebookChat', () => {
  it('submits the question when Enter is pressed', async () => {
    vi.mocked(notebookApi.askQuestion).mockResolvedValue({
      user_message: {
        id: 'message-1',
        role: 'user',
        content: 'When does the project start?',
        citations: [],
        created_at: '2026-12-17T12:00:00Z',
      },
      assistant_message: {
        id: 'message-2',
        role: 'assistant',
        content: 'The project starts in June.',
        citations: [],
        created_at: '2026-12-17T12:00:01Z',
      },
    });
    render(NotebookChat, { props: { notebook } });

    const input = await screen.findByRole('textbox', { name: 'Frage zu den Quellen' });
    await fireEvent.input(input, { target: { value: 'When does the project start?' } });
    await fireEvent.keyDown(input, { key: 'Enter' });

    expect(notebookApi.askQuestion).toHaveBeenCalledWith(
      'notebook-1',
      'When does the project start?',
    );
    expect(await screen.findByText('The project starts in June.')).toBeTruthy();
  });

  it('keeps Shift+Enter and IME confirmation from submitting the question', async () => {
    render(NotebookChat, { props: { notebook } });

    const input = await screen.findByRole('textbox', { name: 'Frage zu den Quellen' });
    await fireEvent.input(input, { target: { value: 'A multi-line question' } });
    await fireEvent.keyDown(input, { key: 'Enter', shiftKey: true });
    await fireEvent.keyDown(input, { key: 'Enter', isComposing: true });

    expect(notebookApi.askQuestion).not.toHaveBeenCalled();
    expect(input).toHaveProperty('value', 'A multi-line question');
  });

  it('renders citations as buttons that can open the in-app PDF viewer', async () => {
    vi.mocked(notebookApi.listChatMessages).mockResolvedValue([
      {
        id: 'message-3',
        role: 'assistant',
        content: 'The result is on page [1].',
        citations: [
          {
            number: 1,
            source_id: 'source-1',
            filename: 'research.pdf',
            page_number: 2,
            quote: 'Supporting evidence.',
          },
        ],
        created_at: '2026-12-17T12:00:00Z',
      },
    ]);

    render(NotebookChat, { props: { notebook } });

    expect(await screen.findByRole('button', { name: '[1]' })).toBeTruthy();
    expect(screen.queryByRole('link', { name: '[1]' })).toBeNull();
  });
});
