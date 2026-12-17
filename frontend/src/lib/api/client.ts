export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

const FALLBACK_MESSAGES: Record<number, string> = {
  401: 'Nicht angemeldet.',
  403: 'Diese Aktion ist nicht erlaubt.',
  429: 'Zu viele Anfragen. Bitte versuche es später erneut.',
};

function errorMessage(status: number, data: unknown): string {
  const detail = (data as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string') return detail;
  return FALLBACK_MESSAGES[status] ?? 'Etwas ist schiefgelaufen. Bitte versuche es erneut.';
}

export async function request<T>(
  path: string,
  options: { method?: string; body?: unknown; rawBody?: BodyInit; contentType?: string } = {},
): Promise<T> {
  const hasBody = options.body !== undefined;
  const hasRawBody = options.rawBody !== undefined;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? 'GET',
      credentials: 'same-origin',
      headers: hasBody
        ? { 'Content-Type': 'application/json' }
        : hasRawBody && options.contentType
          ? { 'Content-Type': options.contentType }
          : undefined,
      body: hasBody ? JSON.stringify(options.body) : options.rawBody,
    });
  } catch {
    throw new ApiError(0, 'Keine Verbindung zum Server. Bitte prüfe deine Internetverbindung.');
  }

  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, errorMessage(response.status, data));
  return data as T;
}
