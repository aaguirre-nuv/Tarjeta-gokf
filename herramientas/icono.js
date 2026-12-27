/* Genera los iconos de la app. Reconstruirlos: node herramientas_icono.js */
const { chromium } = require('playwright');
const K = { bg:'#0D211B', bg2:'#1A4030', verde:'#2E6B52', verde2:'#22543F', hoyo:'#06120E', blanco:'#F2F6EE' };

const marca = (s) => `
  <g transform="translate(256,256) scale(${s}) translate(-256,-256)">
    <circle cx="272" cy="218" r="172" fill="url(#a)"/>
    <circle cx="256" cy="470" r="200" fill="url(#g)"/>
    <rect x="246" y="74" width="20" height="330" rx="10" fill="${K.bg}"/>
    <path d="M266 92 L414 140 L266 188 Z" fill="${K.bg}"/>
    <ellipse cx="256" cy="400" rx="54" ry="17" fill="${K.hoyo}"/>
    <circle cx="128" cy="392" r="28" fill="${K.blanco}"/>
  </g>`;

const svg = (s, t) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="${t}" height="${t}">
  <defs>
    <radialGradient id="f" cx="50%" cy="30%" r="80%">
      <stop offset="0%" stop-color="${K.bg2}"/><stop offset="100%" stop-color="${K.bg}"/></radialGradient>
    <linearGradient id="a" x1="0" y1="0" x2=".9" y2="1">
      <stop offset="0%" stop-color="#FFD84D"/><stop offset="100%" stop-color="#DFA50C"/></linearGradient>
    <linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${K.verde}"/><stop offset="100%" stop-color="${K.verde2}"/></linearGradient>
    <clipPath id="m"><rect width="512" height="512"/></clipPath>
  </defs>
  <rect width="512" height="512" fill="url(#f)"/>
  <g clip-path="url(#m)">${marca(s)}</g></svg>`;

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 512, height: 512 } });
  // la recortable va al 70%: deja el dibujo dentro del circulo seguro que recorta Android
  for (const [f, t, s] of [['icono-192.png',192,1], ['icono-512.png',512,1],
                           ['icono-maskable.png',512,0.70], ['apple-touch-icon.png',180,0.94]]) {
    await p.setViewportSize({ width: t, height: t });
    await p.setContent(`<body style="margin:0">${svg(s, t)}</body>`);
    await p.locator('svg').screenshot({ path: f });
    console.log('generado', f, t + 'x' + t);
  }
  await b.close();
})();
