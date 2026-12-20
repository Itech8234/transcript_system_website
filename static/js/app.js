/* Registra UI helpers */
(function () {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /* ---------------------------------------------------------------- Sidebar */
  const sidebar = $('#app-sidebar');
  const overlay = $('#sidebar-overlay');

  function setSidebar(open) {
    if (!sidebar) return;
    sidebar.classList.toggle('-translate-x-full', !open);
    if (overlay) overlay.classList.toggle('hidden', !open);
    document.body.classList.toggle('overflow-hidden', open && window.innerWidth < 1024);
  }

  document.addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-sidebar-toggle]');
    if (toggle) {
      event.preventDefault();
      setSidebar(sidebar.classList.contains('-translate-x-full'));
      return;
    }
    if (overlay && event.target === overlay) setSidebar(false);
  });

  /* --------------------------------------------------------------- Dropdowns */
  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-dropdown-toggle]');
    $$('[data-dropdown]').forEach((menu) => {
      if (!trigger || menu.id !== trigger.getAttribute('data-dropdown-toggle')) {
        menu.classList.add('hidden');
      }
    });
    if (trigger) {
      const menu = document.getElementById(trigger.getAttribute('data-dropdown-toggle'));
      if (menu) menu.classList.toggle('hidden');
    }
  });

  /* ------------------------------------------------------------------ Toasts */
  const toastRoot = $('#toast-root');
  const icons = {
    success: '<svg viewBox="0 0 20 20" fill="currentColor" class="h-5 w-5"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.857-9.809a.75.75 0 00-1.214-.882l-3.483 4.79-1.88-1.88a.75.75 0 10-1.06 1.061l2.5 2.5a.75.75 0 001.137-.089l4-5.5z" clip-rule="evenodd"/></svg>',
    error: '<svg viewBox="0 0 20 20" fill="currentColor" class="h-5 w-5"><path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-8-5a.75.75 0 01.75.75v4.5a.75.75 0 01-1.5 0v-4.5A.75.75 0 0110 5zm0 10a1 1 0 100-2 1 1 0 000 2z" clip-rule="evenodd"/></svg>',
    info: '<svg viewBox="0 0 20 20" fill="currentColor" class="h-5 w-5"><path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a.75.75 0 000 1.5h.25v3.25a.75.75 0 001.5 0V10.5A1.5 1.5 0 009.75 9H9z" clip-rule="evenodd"/></svg>',
  };
  const tones = {
    success: 'border-emerald-200 bg-white text-emerald-700',
    error: 'border-rose-200 bg-white text-rose-700',
    info: 'border-sky-200 bg-white text-sky-700',
  };

  function showToast(message, type = 'success') {
    if (!toastRoot || !message) return;
    const toast = document.createElement('div');
    toast.className = `toast-enter pointer-events-auto flex w-80 items-start gap-3 rounded-2xl border ${tones[type] || tones.info} p-4 shadow-lift`;
    toast.innerHTML = `
      <span class="mt-0.5 shrink-0 ${type === 'success' ? 'text-emerald-500' : type === 'error' ? 'text-rose-500' : 'text-sky-500'}">${icons[type] || icons.info}</span>
      <p class="flex-1 text-sm font-medium leading-5 text-slate-700">${message}</p>
      <button type="button" class="shrink-0 rounded-lg p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600" aria-label="Dismiss">
        <svg viewBox="0 0 20 20" fill="currentColor" class="h-4 w-4"><path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z"/></svg>
      </button>`;
    toastRoot.appendChild(toast);
    const remove = () => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(12px)';
      toast.style.transition = 'all .2s ease';
      setTimeout(() => toast.remove(), 200);
    };
    toast.querySelector('button').addEventListener('click', remove);
    setTimeout(remove, 5200);
  }

  window.showToast = showToast;

  document.body.addEventListener('toast', (event) => {
    const detail = event.detail || {};
    showToast(detail.message, detail.type || 'success');
  });

  /* ------------------------------------------------------------------ Modals */
  const modalRoot = $('#modal-root');

  function closeModal() {
    if (!modalRoot) return;
    modalRoot.innerHTML = '';
    document.body.classList.remove('overflow-hidden');
  }

  window.closeModal = closeModal;

  document.body.addEventListener('modal:close', closeModal);

  document.addEventListener('click', (event) => {
    if (event.target.closest('[data-modal-close]')) {
      event.preventDefault();
      closeModal();
    }
    if (event.target === modalRoot) closeModal();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeModal();
      setSidebar(false);
    }
  });

  document.body.addEventListener('htmx:afterSwap', (event) => {
    if (event.detail.target && event.detail.target.id === 'modal-root' && modalRoot.innerHTML.trim()) {
      document.body.classList.add('overflow-hidden');
      const focusable = modalRoot.querySelector('input:not([type=hidden]), select, textarea, button');
      if (focusable) setTimeout(() => focusable.focus(), 40);
    }
  });

  document.body.addEventListener('redirect', (event) => {
    if (event.detail && event.detail.value) window.location.href = event.detail.value;
  });

  document.body.addEventListener('refresh', () => {
    window.location.reload();
  });

  document.body.addEventListener('htmx:responseError', () => {
    showToast('Something went wrong. Please try again.', 'error');
  });

  /* --------------------------------------------------------------- Password */
  document.addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-password-toggle]');
    if (!toggle) return;
    const input = document.getElementById(toggle.getAttribute('data-password-toggle'));
    if (!input) return;
    const showing = input.type === 'text';
    input.type = showing ? 'password' : 'text';
    toggle.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
  });

  /* ------------------------------------------------------------- Copy button */
  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-copy]');
    if (!button) return;
    const text = button.getAttribute('data-copy');
    if (!text) return;
    navigator.clipboard.writeText(text).then(() => showToast('Copied to clipboard.', 'success'));
  });

  /* ------------------------------------------------------------ Tabs (hash) */
  document.addEventListener('click', (event) => {
    const tab = event.target.closest('[data-tab-target]');
    if (!tab) return;
    const group = tab.closest('[data-tabs]');
    if (!group) return;
    $$('[data-tab-target]', group).forEach((el) => el.classList.remove('tab-active'));
    $$('[data-tab-panel]', group).forEach((el) => el.classList.add('hidden'));
    tab.classList.add('tab-active');
    const panel = group.querySelector(`[data-tab-panel="${tab.getAttribute('data-tab-target')}"]`);
    if (panel) panel.classList.remove('hidden');
  });
})();
