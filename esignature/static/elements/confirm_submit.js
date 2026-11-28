export default class extends HTMLElement {
  connectedCallback () {
    this.addEventListener('submit', (e) => {
      if (!window.confirm(this.dataset.message)) e.preventDefault()
    })
  }
}
