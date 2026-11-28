export default class extends HTMLElement {
  connectedCallback () {
    const embed = window.docusealBuilder || window.docusealForm

    embed.addEventListener('load', () => this.remove())
    embed.addEventListener('error', () => this.remove())
  }
}
