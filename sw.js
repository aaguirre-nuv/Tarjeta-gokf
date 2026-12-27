/* Guarda la app entera en el móvil para que funcione sin cobertura.
   Al cambiar cualquier fichero de la lista hay que subir VERSION: es lo que
   hace que el navegador se baje la copia nueva. */
const VERSION = 'v22';
const CACHE = 'tarjeta-' + VERSION;

const FICHEROS = [
  './',
  './index.html',
  './manifest.json',
  './datos/cuartillos.json',
  './icono-192.png',
  './icono-512.png',
  './icono-maskable.png',
  './apple-touch-icon.png',
  './fuentes/barlow-500-latin.woff2',
  './fuentes/barlow-500-latin-ext.woff2',
  './fuentes/barlow-600-latin.woff2',
  './fuentes/barlow-600-latin-ext.woff2',
  './fuentes/barlow-700-latin.woff2',
  './fuentes/barlow-700-latin-ext.woff2',
  './fuentes/inter-latin.woff2',
  './fuentes/inter-latin-ext.woff2'
];

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    // cache:'reload' para que no se guarde una copia vieja del navegador
    await c.addAll(FICHEROS.map(u => new Request(u, { cache: 'reload' })));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const viejas = (await caches.keys()).filter(n => n !== CACHE);
    await Promise.all(viejas.map(n => caches.delete(n)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  if (new URL(req.url).origin !== location.origin) return;   // lo de fuera, al navegador
  // Fuera del ambito de la app (p.ej. los datos del microsite de Cuartillos)
  // no tocamos nada: si no, "Actualizar" devolveria siempre la copia guardada.
  if (!req.url.startsWith(self.registration.scope)) return;
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const copia = await c.match(req, { ignoreSearch: true });
    if (copia) return copia;                                  // primero la copia: instantáneo y sin red
    try {
      const res = await fetch(req);
      if (res && res.ok && res.type === 'basic') c.put(req, res.clone());
      return res;
    } catch (err) {
      if (req.mode === 'navigate') {                          // sin red: le damos la app igual
        const idx = await c.match('./index.html');
        if (idx) return idx;
      }
      throw err;
    }
  })());
});
