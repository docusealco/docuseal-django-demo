export default class extends HTMLElement {
  connectedCallback () {
    this.addEventListener('click', () => {
      const button = this.querySelector('button')

      navigator.clipboard.writeText(this.dataset.text).then(() => {
        button.dataset.copied = ''

        setTimeout(() => { delete button.dataset.copied }, 2000)
      })
    })
  }
}
