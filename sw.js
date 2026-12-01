// オフラインでも開けるようにするための service worker（医学系7分野と血液浄化の両方のドリルで共通）。
// 公開し直すたびに VERSION を変えると、新しいファイルに入れかわります。
var VERSION = 'kokushi-2026-12-01b';
var FIGS = 'kokushi-figs-v1';   // 血液浄化の図（暗号化したまま保存。大きいので、VERSION が変わっても残す）
var SHELL = [
  './', 'index.html', 'js/config.js', 'js/fb.js', 'manifest.webmanifest',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png',
  'data/content.json', 'data/questions.enc', 'data/chapters.enc',
  'img/19AM9_1.png', 'img/25AM6_1.png', 'img/26AM3_1.png', 'img/26AM6_1.png', 'img/26PM3_1.png', 'img/27PM8_1.png',
  'img/28AM6_1.png', 'img/29PM3_1.png', 'img/31AM2_1.png', 'img/31PM2_1.png', 'img/33PM1_1.png', 'img/35AM16_1.png',
  'img/35AM25_1.png', 'img/36AM2_1.png', 'img/36PM1_1.png', 'img/36PM8_1.png',
  'ketsueki/', 'ketsueki/index.html', 'ketsueki/manifest.webmanifest',
  'ketsueki/icons/icon-192.png', 'ketsueki/icons/apple-touch-icon.png',
  'ketsueki/data/content.json', 'ketsueki/data/questions.enc'
];
// いつも新しいものを取りにいくファイル（つながらないときだけ保存してある写しを使う）
var FRESH = /\/(index\.html|admin\.html|js\/config\.js|data\/content\.json)?$/;
function cacheFor(path){ return /\/ketsueki\/img\//.test(path) ? FIGS : VERSION; }

self.addEventListener('install', function(e){
  e.waitUntil(caches.open(VERSION).then(function(c){
    return c.addAll(SHELL.map(function(u){ return new Request(u, {cache:'reload'}); }));
  }).then(function(){ return self.skipWaiting(); }));
});
self.addEventListener('activate', function(e){
  e.waitUntil(caches.keys().then(function(keys){
    return Promise.all(keys.filter(function(k){ return k !== VERSION && k !== FIGS; }).map(function(k){ return caches.delete(k); }));
  }).then(function(){ return self.clients.claim(); }));
});
function put(req, res){
  if (res && res.ok){ var copy = res.clone(); caches.open(cacheFor(new URL(req.url).pathname)).then(function(c){ c.put(req, copy); }); }
  return res;
}
self.addEventListener('fetch', function(e){
  var req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;   // Firebase などほかのサイトへの通信には手を出さない
  var path = url.pathname;
  if (req.mode === 'navigate' || FRESH.test(path) || req.cache === 'reload' || req.cache === 'no-cache'){
    e.respondWith(fetch(req).then(function(res){ return put(req, res); }).catch(function(){
      return caches.match(req, {ignoreSearch:true}).then(function(r){
        return r || caches.match(/\/ketsueki\//.test(path) ? 'ketsueki/index.html' : 'index.html');
      });
    }));
    return;
  }
  e.respondWith(caches.match(req, {ignoreSearch:true}).then(function(r){
    return r || fetch(req).then(function(res){ return put(req, res); });
  }));
});
