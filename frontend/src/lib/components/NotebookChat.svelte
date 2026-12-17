<script lang="ts">
  import { onMount } from 'svelte';
  import * as notebookApi from '../api/notebooks';
  import PdfViewer from './PdfViewer.svelte';

  let { notebook }: { notebook: notebookApi.Notebook } = $props();

  let messages = $state<notebookApi.ChatMessage[]>([]);
  let question = $state('');
  let loading = $state(true);
  let sending = $state(false);
  let error = $state<string | null>(null);
  let activeCitation = $state<notebookApi.Citation | null>(null);

  onMount(() => {
    void loadMessages();
  });

  async function loadMessages(): Promise<void> {
    loading = true;
    error = null;
    try {
      messages = await notebookApi.listChatMessages(notebook.id);
    } catch (cause) {
      error = errorMessage(cause);
    } finally {
      loading = false;
    }
  }

  async function submitQuestion(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const text = question.trim();
    if (!text || sending) return;

    error = null;
    sending = true;
    try {
      const turn = await notebookApi.askQuestion(notebook.id, text);
      messages = [...messages, turn.user_message, turn.assistant_message];
      question = '';
    } catch (cause) {
      error = errorMessage(cause);
    } finally {
      sending = false;
    }
  }

  function submitQuestionOnEnter(event: KeyboardEvent): void {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    if (event.currentTarget instanceof HTMLTextAreaElement) {
      event.currentTarget.form?.requestSubmit();
    }
  }

  function answerParts(message: notebookApi.ChatMessage) {
    return message.content
      .split(/(\[\d+\])/g)
      .filter(Boolean)
      .map((text) => {
        const number = /^\[(\d+)\]$/.exec(text)?.[1];
        return {
          text,
          citation: number
            ? message.citations.find((item) => item.number === Number(number))
            : undefined,
        };
      });
  }

  function openCitation(citation: notebookApi.Citation | undefined): void {
    if (citation) activeCitation = citation;
  }

  function errorMessage(cause: unknown): string {
    return cause instanceof Error ? cause.message : 'Der Chat konnte nicht geladen werden.';
  }
</script>

<section class="mt-4 space-y-4 border-t border-slate-200 pt-4">
  <div>
    <h3 class="font-medium">Fragen an „{notebook.title}“</h3>
    <p class="text-sm text-slate-600">Antworten werden anhand der verarbeiteten PDF-Quellen erstellt.</p>
  </div>

  {#if error}
    <p role="alert" class="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>
  {/if}

  {#if loading}
    <p role="status" class="text-sm text-slate-600">Gespräch wird geladen …</p>
  {:else}
    <ol class="space-y-4">
      {#each messages as message (message.id)}
        <li class:ml-6={message.role === 'assistant'} class="rounded-lg bg-slate-50 p-3">
          <p class="mb-1 text-xs font-semibold uppercase text-slate-500">
            {message.role === 'user' ? 'Du' : 'Antwort'}
          </p>
          <p class="whitespace-pre-wrap text-sm">
            {#each answerParts(message) as part, index (`${message.id}-${index}`)}
              {#if part.citation}
                <button
                  type="button"
                  class="font-medium text-blue-700 underline"
                  onclick={() => openCitation(part.citation)}
                  title={`${part.citation.filename}, Seite ${part.citation.page_number}: ${part.citation.quote}`}
                >{part.text}</button>
              {:else}
                {part.text}
              {/if}
            {/each}
          </p>
        </li>
      {/each}
    </ol>
    {#if messages.length === 0}
      <p class="text-sm text-slate-600">Lade zuerst ein PDF hoch und stelle dann deine erste Frage.</p>
    {/if}

    <form class="space-y-2" onsubmit={submitQuestion}>
      <label class="sr-only" for={`question-${notebook.id}`}>Frage zu den Quellen</label>
      <textarea
        id={`question-${notebook.id}`}
        class="min-h-24 w-full rounded border border-slate-300 px-3 py-2 text-base"
        bind:value={question}
        maxlength="2000"
        onkeydown={submitQuestionOnEnter}
        placeholder="Stelle eine Frage zu deinen Quellen …"
        required
      ></textarea>
      <button
        type="submit"
        class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50"
        disabled={sending || !question.trim()}
      >
        {sending ? 'Antwort wird erstellt …' : 'Frage senden'}
      </button>
    </form>
  {/if}
</section>

{#if activeCitation}
  <PdfViewer
    fileUrl={notebookApi.sourceFileUrl(notebook.id, activeCitation.source_id)}
    filename={activeCitation.filename}
    initialPage={activeCitation.page_number}
    onClose={() => (activeCitation = null)}
  />
{/if}
