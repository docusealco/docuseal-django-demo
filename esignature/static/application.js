import ClipboardCopy from './elements/clipboard_copy.js'
import ConfirmSubmit from './elements/confirm_submit.js'
import DownloadButton from './elements/download_button.js'
import EmbedLoading from './elements/embed_loading.js'
import FieldsRequired from './elements/fields_required.js'
import SyncTemplate from './elements/sync_template.js'

window.customElements.define('clipboard-copy', ClipboardCopy)
window.customElements.define('confirm-submit', ConfirmSubmit)
window.customElements.define('download-button', DownloadButton)
window.customElements.define('embed-loading', EmbedLoading)
window.customElements.define('fields-required', FieldsRequired)
window.customElements.define('sync-template', SyncTemplate)

document.addEventListener('submit', (e) => {
  if (!e.defaultPrevented && e.submitter) e.submitter.disabled = true
})

window.addEventListener('pageshow', (e) => {
  if (e.persisted) document.querySelectorAll('button[type="submit"]:disabled').forEach((button) => { button.disabled = false })
})
