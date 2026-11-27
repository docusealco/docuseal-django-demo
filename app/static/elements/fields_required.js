export default class extends HTMLElement {
  connectedCallback () {
    window.docusealBuilder.addEventListener('load', (e) => this.toggle(e.detail))
    window.docusealBuilder.addEventListener('change', (e) => this.toggle(e.detail))
  }

  toggle (template) {
    this.inert = template.fields.length === 0
  }
}
