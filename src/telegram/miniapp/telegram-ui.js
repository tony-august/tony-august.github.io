/* Shared web navigation; Telegram controls are enabled only inside Telegram. */
(() => {
  'use strict';
  if (window.parent !== window && location.pathname.endsWith('/yt-player.html') && new URLSearchParams(location.search).get('inline') === '1') return;
  const app = window.Telegram?.WebApp;
  const telegram = app && app.platform !== 'unknown';
  const launch = new URL(location.href);
  const zone = launch.searchParams.get('zone');
  // The official SDK consumes launch parameters before this deferred script runs.
  if ([...new URLSearchParams(launch.hash.slice(1)).keys()].some(key => key.startsWith('tgWebApp'))) launch.hash = '';
  if (!launch.hash && ['back','legs','neck','chest','belly','arms','face'].includes(zone)) launch.hash = '#zone/' + zone + '/all';
  launch.searchParams.delete('zone');
  if (launch.href !== location.href) history.replaceState(null, '', launch.href);

  const base = new URL('./', location.href);
  const page = location.pathname.split('/').pop() || 'index.html';
  const routeKey = 'august.web.return.v1';
  const localPage = name => new URL(name, base).href;
  const readStoredRoute = () => {
    try {
      const target = new URL(sessionStorage.getItem(routeKey) || 'index.html#zone/back/all', base);
      if (target.origin === location.origin && target.pathname.startsWith(base.pathname)
          && (target.pathname === base.pathname || /\/(?:index|library|study|video)\.html$/.test(target.pathname))) return target.href;
    } catch (_) { /* Session storage is optional. */ }
    return localPage('index.html#zone/back/all');
  };
  const remember = () => {
    if (['yt-player.html','yt-source.html','yt-close.html'].includes(page)) return;
    try { sessionStorage.setItem(routeKey, location.href); } catch (_) { /* Session storage is optional. */ }
  };
  function target() {
    if (document.querySelector('dialog[open]')) return 'dialog';
    if (page === 'library.html') {
      const [zone = 'back', mode = 'theory', card, image] = location.hash.slice(1).split('/');
      if (image) return '#' + [zone,mode,card].join('/');
      if (card) return '#' + [zone,mode].join('/');
      return localPage('index.html#zone/' + (['back','legs','neck','chest','belly','arms','face'].includes(zone) ? zone : 'back') + '/all');
    }
    if (page === 'study.html') {
      const link = document.querySelector('#screen a.back[href]');
      return link && link.href !== location.href ? link.href : localPage('index.html#zone/back/all');
    }
    if (page !== 'index.html') {
      const stored = readStoredRoute();
      return stored !== location.href ? stored : localPage('index.html#zone/back/all');
    }
    const [section, zone = 'back', type, card, field] = location.hash.slice(1).split('/');
    if (section === 'zone' && card) {
      if (field && field !== 'theory') return '#zone/' + [zone,type,card,'theory'].join('/');
      return '#zone/' + [zone,type || 'all'].join('/');
    }
    if (section === 'atlas') return type ? '#atlas/' + zone : '#zone/' + zone + '/all';
    if (section === 'videos') return '#zone/' + zone + '/all';
    if (section === 'tools' || section === 'palpation') return '#zone/' + [zone,type || 'all',...(card ? [card,'theory'] : [])].join('/');
    return null;
  }
  function returnToExercise() {
    window.youtubePlayerPause?.();
    const destination = readStoredRoute();
    // Keep the browser's earlier scroll/history entry when we came from the course.
    try {
      const referrer = new URL(document.referrer);
      if (history.length > 1 && referrer.origin === location.origin && referrer.pathname.startsWith(base.pathname)
          && !/\/yt-(?:player|source|close)\.html$/.test(referrer.pathname)) { history.back(); return; }
    } catch (_) { /* Direct entry has no referrer. */ }
    location.replace(destination);
  }
  function back() {
    if (page === 'yt-player.html' || page === 'yt-source.html' || page === 'yt-close.html') { returnToExercise(); return; }
    const next = target();
    if (next === 'dialog') { window.CourseAnatomyViewer?.close(); return; }
    if (next) location.assign(next);
  }
  function update() {
    if (telegram && app.isVersionAtLeast('6.1')) {
      if (target()) app.BackButton.show(); else app.BackButton.hide();
    }
  }
  window.BackManager = {back, target, update, remember, returnToExercise};
  // Canonical routes and theory/practice switches use replaceState rather than hashchange.
  for (const method of ['pushState','replaceState']) {
    const original = history[method].bind(history);
    history[method] = (...args) => { const result = original(...args); queueMicrotask(update); return result; };
  }
  window.addEventListener('hashchange', update);
  window.addEventListener('popstate', update);
  window.addEventListener('pageshow', update);
  document.addEventListener('toggle', update, true);
  new MutationObserver(update).observe(document.documentElement, {subtree:true, attributes:true, attributeFilter:['open']});
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const destination = new URL(link.href, location.href);
    if (destination.origin === location.origin && /\/yt-(?:player|source)\.html$/.test(destination.pathname)) remember();
    if (destination.origin === location.origin && /\/yt-close\.html$/.test(destination.pathname)) {
      event.preventDefault(); returnToExercise(); return;
    }
    if (destination.origin !== location.origin && /^https?:$/.test(destination.protocol)) {
      window.youtubePlayerPause?.();
      window.dispatchEvent(new Event('augustpause'));
      if (telegram && app.isVersionAtLeast('6.4')) { event.preventDefault(); app.openLink(destination.href); }
      else { link.target = '_blank'; link.rel = 'noopener noreferrer'; }
    }
  });
  if (/\/telegram\/$/.test(base.pathname) && page === 'index.html') {
    const link = document.createElement('a');
    link.href = new URL('../open-lesson/?from=telegram', base).href;
    link.textContent = 'Открытый урок с видео · Продольное поглаживание одной ладонью';
    link.className = 'video-source';
    const bar = document.createElement('nav');
    bar.setAttribute('aria-label', 'Открытый урок'); bar.append(link); document.body.prepend(bar);
  }
  if (telegram) {
    app.ready(); app.expand();
    if (app.isVersionAtLeast('7.7')) app.disableVerticalSwipes();
    if (app.isVersionAtLeast('6.1')) app.BackButton.onClick(back);
    app.onEvent('deactivated', () => { window.youtubePlayerPause?.(); window.dispatchEvent(new Event('augustpause')); });
    app.onEvent('activated', () => { window.youtubePlayerResume?.(); window.dispatchEvent(new Event('augustresume')); });
  }
  if (page === 'yt-close.html') returnToExercise();
  update();
})();
