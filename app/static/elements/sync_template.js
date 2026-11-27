export default class extends HTMLElement {
  connectedCallback () {
    window.docusealBuilder.addEventListener('click', (e) => this.onClick(e))
    window.docusealBuilder.addEventListener('save', (e) => this.sync(e.detail))
  }

  onClick (e) {
    const path = e.composedPath()
    const customButton = path.find((element) => element.id === 'custom_button')

    if (customButton) {
      e.preventDefault()

      this.redirectUrl = customButton.href

      window.docusealBuilder.save()
    } else if (path.some((element) => element.id === 'save_button')) {
      this.redirectUrl = this.dataset.redirectUrl
    } else {
      this.redirectUrl = null
    }
  }

  async sync (template) {
    const body = JSON.stringify({
      name: template.name,
      roles: template.submitters.map((submitter) => submitter.name)
    })

    if (body !== this.body) {
      this.body = body

      await fetch(this.dataset.url, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]').content
        },
        body
      })
    }

    if (this.redirectUrl && template.fields.length) window.location.assign(this.redirectUrl)
  }
}
