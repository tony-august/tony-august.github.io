(() => {
  'use strict';
  const selected = new URLSearchParams(location.search).get('source');
  const names = {'august-anatomy':'Анатомический разбор','august-practice':'Практический показ','august-anatomy-tatiana':'Обновлённые схемы движений'};
  fetch('youtube-sources.json', {cache:'no-store'}).then(response => {
    if (!response.ok) throw Error('sources');
    return response.json();
  }).then(sources => {
    const entries = selected && Object.hasOwn(sources, selected) ? [[selected,sources[selected]]] : Object.entries(sources);
    let count = 0;
    for (const [source, id] of entries) {
      if (!/^[A-Za-z0-9_-]{11}$/.test(id)) continue;
      const row = document.createElement('p'), link = document.createElement('a');
      link.className = 'external'; link.href = 'https://www.youtube.com/watch?v=' + encodeURIComponent(id);
      link.textContent = (names[source] || 'Видеоурок') + ' · Смотреть в YouTube ↗';
      row.append(link); document.querySelector('#sources').append(row); count++;
    }
    document.querySelector('#status').textContent = count ? 'Ссылки на показы готовы.' : 'Ссылка на этот показ пока не добавлена.';
  }).catch(() => { document.querySelector('#status').textContent = 'Не удалось загрузить список. Вернитесь к материалам и попробуйте ещё раз.'; });
})();
