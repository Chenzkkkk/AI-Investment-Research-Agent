/* GSAP owns interaction feedback only. Research contents never wait for an animation. */
(() => {
  const root = document.documentElement;
  const theme = window.__zhRequestedTheme || 'light';
  const previous = root.dataset.zhTheme;
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  root.dataset.zhTheme = theme;
  if (!window.gsap) return;
  if (previous && previous !== theme && !reduceMotion.matches) {
    gsap.fromTo('[data-testid="stMain"]', {opacity:0.86}, {
      opacity:1, duration:0.24, ease:'power1.out', clearProps:'opacity', overwrite:'auto'
    });
  }
  if (window.__zhMotionInstalled) return;
  window.__zhMotionInstalled = true;
  const actionable = '.stButton button:not(:disabled), [data-testid="stFormSubmitButton"] button:not(:disabled), .zh-report-row';
  const feedback = (event, scale, duration) => {
    if (reduceMotion.matches || !(event.target instanceof Element)) return;
    const target = event.target.closest(actionable);
    if (!target) return;
    gsap.to(target, {scale, duration, ease:'power2.out', overwrite:'auto',
      ...(scale === 1 ? {clearProps:'transform'} : {})});
  };
  document.addEventListener('pointerdown', event => feedback(event,0.985,0.12));
  document.addEventListener('pointerup', event => feedback(event,1,0.2));
  document.addEventListener('pointercancel', event => feedback(event,1,0.2));
  document.addEventListener('pointerout', event => {
    if (event.target instanceof Element && event.target.closest(actionable) &&
        !event.target.closest(actionable).contains(event.relatedTarget)) feedback(event,1,0.2);
  });
})();
