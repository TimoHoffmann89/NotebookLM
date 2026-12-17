import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, request } from './client';

function mockFetch(response: Response | Error) {
  const fetchMock = vi.fn(async () => {
    if (response instanceof Error) throw response;
    return response;
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('request', () => {
  it('returns parsed JSON and sends JSON bodies with the /api prefix', async () => {
    const fetchMock = mockFetch(Response.json({ ok: true }));

    const result = await request<{ ok: boolean }>('/x', { method: 'POST', body: { a: 1 } });

    expect(result).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/x',
      expect.objectContaining({
        method: 'POST',
        body: '{"a":1}',
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });

  it('returns undefined for 204', async () => {
    mockFetch(new Response(null, { status: 204 }));

    expect(await request('/logout', { method: 'POST' })).toBeUndefined();
  });

  it('sends raw PDF bodies without JSON serialization', async () => {
    const fetchMock = mockFetch(Response.json({ id: 'source-1' }, { status: 202 }));
    const file = new Blob(['%PDF-1.7'], { type: 'application/pdf' });

    await request('/notebooks/1/sources', {
      method: 'POST',
      rawBody: file,
      contentType: 'application/pdf',
    });

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/notebooks/1/sources',
      expect.objectContaining({
        method: 'POST',
        body: file,
        headers: { 'Content-Type': 'application/pdf' },
      }),
    );
  });

  it('uses the German detail sent by the server', async () => {
    mockFetch(
      Response.json({ detail: 'Dieser Benutzername ist bereits vergeben.' }, { status: 409 }),
    );

    await expect(request('/x')).rejects.toMatchObject({
      status: 409,
      message: 'Dieser Benutzername ist bereits vergeben.',
    });
  });

  it('falls back to a German message when the body is not JSON', async () => {
    mockFetch(new Response('boom', { status: 429 }));

    await expect(request('/x')).rejects.toMatchObject({
      status: 429,
      message: 'Zu viele Anfragen. Bitte versuche es später erneut.',
    });
  });

  it('maps network failures to status 0', async () => {
    mockFetch(new TypeError('Failed to fetch'));

    const error = await request('/x').catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 0 });
  });
});
