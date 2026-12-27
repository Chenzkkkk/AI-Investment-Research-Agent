try {
  document.documentElement.dataset.theme =
    localStorage.getItem('zhiheng.theme.v3') || localStorage.getItem('zhiheng.theme.v2') || 'dark'
} catch {
  /* local storage disabled */
}
