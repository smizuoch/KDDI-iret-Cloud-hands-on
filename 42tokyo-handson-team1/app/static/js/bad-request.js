// 戻り先が同じサイト内と確認できる場合だけ、ブラウザ履歴を使う。
const back = document.querySelector('#go-back');
const nav = window.navigation;
const previous = nav?.currentEntry
  ? nav.entries()[nav.currentEntry.index - 1]?.url
  : document.referrer;

if (history.length > 1 && previous && previous !== location.href &&
    new URL(previous).origin === location.origin) {
  back.hidden = false;
  back.addEventListener('click', () => history.back());
}
