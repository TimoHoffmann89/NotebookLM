<script lang="ts">
  import type { Snippet } from 'svelte';
  import { onMount } from 'svelte';
  import { auth } from '../stores/auth.svelte';
  import AuthForm from './AuthForm.svelte';

  let { children }: { children: Snippet } = $props();

  let mode = $state<'login' | 'register'>('login');

  onMount(() => {
    void auth.init();
  });
</script>

{#if auth.loading}
  <p class="p-4 text-slate-600">Lädt …</p>
{:else if auth.user}
  {@render children()}
{:else}
  <AuthForm {mode} onswitch={() => (mode = mode === 'login' ? 'register' : 'login')} />
{/if}
