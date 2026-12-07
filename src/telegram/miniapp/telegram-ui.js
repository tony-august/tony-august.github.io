(() => {
  const app = window.Telegram?.WebApp;
  const launch = new URL(location.href);
  const zone = launch.searchParams.get('zone');
  const fromTelegram = [...new URLSearchParams(launch.hash.slice(1)).keys()].some(key => key.startsWith('tgWebApp'));
  if (fromTelegram) launch.hash = '';
  if (!launch.hash && ['back','legs','neck','chest','belly','arms','face'].includes(zone)) launch.hash = '#zone/' + zone + '/all';
  launch.searchParams.delete('zone');
  if (launch.href !== location.href) history.replaceState(null, '', launch.href);
  document.addEventListener('DOMContentLoaded', () => {
    if (!/\/telegram\/(?:index\.html)?$/.test(location.pathname)) return;
    const link = document.createElement('a');
    link.href = '/open-lesson/?from=telegram';
    link.textContent = 'Открытый урок с видео · Продольное поглаживание одной ладонью';
    link.className = 'video-source';
    const bar = document.createElement('nav');
    bar.setAttribute('aria-label', 'Открытый урок');
    bar.append(link);
    document.body.prepend(bar);
  });
  if (!app || app.platform === 'unknown') return;
  app.ready();
  app.expand();
  if (app.isVersionAtLeast('7.7')) app.disableVerticalSwipes();
  if (!app.isVersionAtLeast('6.1')) return;

  const onMapPage = /\/(?:index\.html)?$/.test(location.pathname);
  function backRoute() {
    if (!onMapPage) return 'index.html#zone/back/all';
    const [page, zone, type, card, image] = location.hash.slice(1).split('/');
    if (page === 'atlas') return type ? '#atlas/' + zone : '#zone/' + zone + '/all';
    if (page !== 'zone' || !card) return null;
    return ['#zone', zone, type, ...(image ? [card] : [])].join('/');
  }
  function updateBack() {
    if (backRoute()) app.BackButton.show();
    else app.BackButton.hide();
  }
  app.BackButton.onClick(() => {
    const target = backRoute();
    if (target) location.assign(target);
  });
  document.addEventListener('DOMContentLoaded', updateBack);
  window.addEventListener('hashchange', updateBack);
})();
