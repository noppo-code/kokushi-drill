// 全分野版 国試ドリル（先生の確認用のページ new/）の service worker。
var VERSION = 'kokushi-new-2026-12-11a';
var D2 = 'kokushi-d2-v1';       // 問題データと図（暗号化したまま保存）
var SHELL = ['./', 'index.html', '../js/config.js', '../js/fb.js', '../d2/content.json'];
var FRESH = /\/(index\.html|js\/config\.js|d2\/content\.json)?$/;
self.addEventListener('install', function(e){
  e.waitUntil(caches.open(VERSION).then(function(c){ return c.addAll(SHELL.map(function(u){ return new Request(u, {cache:'reload'}); })); }).then(function(){ return self.skipWaiting(); }));
});
self.addEventListener('activate', function(e){     // ほかのページ（いまのドリル）のキャッシュには手を出さない
  e.waitUntil(caches.keys().then(function(keys){
    return Promise.all(keys.filter(function(k){ return k.indexOf('kokushi-new-') === 0 && k !== VERSION; }).map(function(k){ return caches.delete(k); }));
  }).then(function(){ return self.clients.claim(); }));
});
function put(req, res){ if (res && res.ok){ var copy = res.clone(); caches.open(VERSION).then(function(c){ c.put(req, copy); }); } return res; }

function d2(req, url){
  return caches.open(D2).then(function(c){
    var net = function(){
      return fetch(req).then(function(res){
        if (res && res.ok){
          var copy = res.clone();
          c.put(req, copy).then(function(){ return c.keys(); }).then(function(keys){
            keys.forEach(function(k){ var u = new URL(k.url); if (u.pathname === url.pathname && u.search !== url.search) c.delete(k); });   // 古い版を消す
          }).catch(function(){});
        }
        return res;
      });
    };
    // 「取り直し」をたのまれたときは先に通信する。つながらなければ、保存してある写しを使う
    if (req.cache === 'reload') return net().catch(function(e){ return c.match(req).then(function(hit){ if (hit) return hit; throw e; }); });
    return c.match(req).then(function(hit){ return hit || net(); });
  });
}

self.addEventListener('fetch', function(e){
  var req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  var path = url.pathname;
  if (/\/d2\/.+\.enc$/.test(path)){ e.respondWith(d2(req, url)); return; }
  if (req.mode === 'navigate' || FRESH.test(path) || req.cache === 'reload' || req.cache === 'no-cache'){
    e.respondWith(fetch(req).then(function(res){ return put(req, res); }).catch(function(){
      return caches.match(req, {ignoreSearch:true}).then(function(r){ return r || caches.match('index.html'); });
    }));
    return;
  }
  e.respondWith(caches.match(req, {ignoreSearch:true}).then(function(r){ return r || fetch(req).then(function(res){ return put(req, res); }); }));
});
