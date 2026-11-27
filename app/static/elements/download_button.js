export default class extends HTMLElement {
  connectedCallback () {
    this.addEventListener('click', () => this.download())
  }

  get button () {
    return this.querySelector('button')
  }

  download () {
    if (this.button.disabled) return

    this.button.disabled = true

    fetch(this.dataset.src, { headers: { Accept: 'application/json' } }).then(async (response) => {
      const { url } = await response.json()

      await this.save(url)
    }).catch(() => {
      alert('Failed to download the file')
    }).finally(() => {
      this.button.disabled = false
    })
  }

  async save (url) {
    const response = await fetch(url)
    const blobUrl = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')

    link.href = blobUrl
    link.setAttribute('download', decodeURI(url.split('/').pop()))

    link.click()

    URL.revokeObjectURL(blobUrl)
  }
}
