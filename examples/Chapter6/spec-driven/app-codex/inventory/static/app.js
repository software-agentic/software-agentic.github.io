(() => {
  const dialog = document.querySelector('#confirm-dialog');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  const message = dialog.querySelector('#confirm-message');
  const accept = dialog.querySelector('#confirm-accept');
  let pendingForm = null;
  document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (event) => {
      if (form.dataset.confirmed === 'true') return;
      event.preventDefault();
      pendingForm = form;
      message.textContent = form.dataset.confirm;
      accept.textContent = form.dataset.confirmAction || '実行する';
      dialog.showModal();
      dialog.querySelector('[value="cancel"]').focus();
    });
  });
  dialog.addEventListener('close', () => {
    if (dialog.returnValue === 'confirm' && pendingForm) {
      pendingForm.dataset.confirmed = 'true';
      pendingForm.requestSubmit();
    }
    pendingForm = null;
  });
})();
