import { request } from './client';

export interface Notebook {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Source {
  id: string;
  filename: string;
  size_bytes: number;
  page_count: number | null;
  status: 'pending' | 'processing' | 'ready' | 'failed';
  error_message: string | null;
  created_at: string;
}

export interface Citation {
  number: number;
  source_id: string;
  filename: string;
  page_number: number;
  quote: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations: Citation[];
  created_at: string;
}

export interface ChatTurn {
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

export const listNotebooks = () => request<Notebook[]>('/notebooks');

export const createNotebook = (title: string) =>
  request<Notebook>('/notebooks', { method: 'POST', body: { title } });

export const renameNotebook = (id: string, title: string) =>
  request<Notebook>(`/notebooks/${id}`, { method: 'PATCH', body: { title } });

export const deleteNotebook = (id: string) =>
  request<void>(`/notebooks/${id}`, { method: 'DELETE' });

export const listSources = (notebookId: string) =>
  request<Source[]>(`/notebooks/${notebookId}/sources`);

export const uploadSource = (notebookId: string, file: File) =>
  request<Source>(
    `/notebooks/${notebookId}/sources?${new URLSearchParams({ filename: file.name })}`,
    { method: 'POST', rawBody: file, contentType: 'application/pdf' },
  );

export const deleteSource = (notebookId: string, sourceId: string) =>
  request<void>(`/notebooks/${notebookId}/sources/${sourceId}`, { method: 'DELETE' });

export const sourceFileUrl = (notebookId: string, sourceId: string) =>
  `/api/notebooks/${notebookId}/sources/${sourceId}/file`;

export const listChatMessages = (notebookId: string) =>
  request<ChatMessage[]>(`/notebooks/${notebookId}/chat`);

export const askQuestion = (notebookId: string, question: string) =>
  request<ChatTurn>(`/notebooks/${notebookId}/chat`, {
    method: 'POST',
    body: { question },
  });
