#!/usr/bin/env python3
"""Trae de cuartillos-golf- lo que esta app necesita y lo deja en datos/cuartillos.json.

La app funciona sin cobertura, así que no puede depender de la red: aquí se
genera una instantánea pequeña que viaja en el repo. Dentro de la app hay un
botón para refrescarla cuando sí hay señal.

De campos.json salen las tarjetas oficiales (par y hándicap de cada hoyo,
valor de campo y slope por juego de barras). De jugadores.json, los socios de
la temporada. No se copia nada más: la licencia y el nombre completo se quedan
donde están.

El hándicap sale del Worker del club, que es la única fuente viva:
GET /handicaps/<licencia> devuelve la serie de cada socio desde su base D1,
que un cron refresca con lo que publica golfdirecto. Es público a propósito
(«el hándicap lo ve todo el mundo», 2026-12-08).

Los JSON del repo no valen por sí solos: handicaps.json lleva sin tocarse
desde el 2025-11-22, y las tarjetas solo traen el hándicap del día de cada
torneo, así que entre torneos se quedan atrás. Se usan de respaldo, con la
temporada en curso y la anterior, por si el Worker no responde.

    python3 herramientas/importar_cuartillos.py                  # repo al lado
    python3 herramientas/importar_cuartillos.py --repo ../otro
    python3 herramientas/importar_cuartillos.py --url            # desde la web
"""
import argparse, json, os, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

WEB = 'https://aaguirre-nuv.github.io/cuartillos-golf-/datos/'
WORKER = 'https://cuartillos.cuartillos-golf.workers.dev/handicaps/'
# Cloudflare rechaza el User-Agent por defecto de urllib con un 403
AGENTE = 'tarjeta-golf/1.0'
AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carga(nombre, repo, url):
    if url:
        return pide(WEB + nombre)
    with open(os.path.join(repo, 'datos', nombre), encoding='utf-8') as f:
        return json.load(f)


def pide(url, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': AGENTE, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def del_worker(licencias):
    """El último hándicap de cada licencia según el Worker del club."""
    def una(lic):
        try:
            serie = (pide(WORKER + lic, 20) or {}).get('serie') or []
            return lic, (serie[-1]['f'], serie[-1]['h']) if serie else None
        except Exception:
            return lic, None
    with ThreadPoolExecutor(6) as ex:
        return {lic: v for lic, v in ex.map(una, licencias) if v}


def campos(datos):
    """Una entrada por campo y juego de barras, solo si la tarjeta está completa."""
    hoyos = {}
    for h in datos['hoyos']:
        hoyos.setdefault(h['campoBarra'], {})[h['hoyo']] = h
    salida, descartados = [], []
    for s in datos['slope']:
        clave = s['campoBarra']
        hh = hoyos.get(clave, {})
        if sorted(hh) != list(range(1, 19)):
            descartados.append((clave, 'no tiene los 18 hoyos')); continue
        par = [hh[i]['par'] for i in range(1, 19)]
        si = [hh[i]['handicap'] for i in range(1, 19)]
        # la app exige que los hándicaps de hoyo sean del 1 al 18 sin repetir
        if sorted(si) != list(range(1, 19)):
            descartados.append((clave, 'hándicaps de hoyo repetidos o fuera de rango')); continue
        if any(p is None for p in par) or not s.get('valorCampoTotal') or not s.get('valorSlopeTotal'):
            descartados.append((clave, 'faltan par, valor de campo o slope')); continue
        salida.append({'n': '%s · %s' % (s['campo'], s['barras']),
                       'campo': s['campo'],
                       'vc': round(float(s['valorCampoTotal']), 1),
                       'sl': int(s['valorSlopeTotal']),
                       'par': par, 'si': si})
    salida.sort(key=lambda c: (c['campo'], c['n']))
    return salida, descartados


def ultimo_handicap(hcp, tarjetas):
    """El hándicap más reciente de cada jugador, mire donde mire."""
    u = {}

    def pon(nombre, fecha, h):
        if not nombre or not fecha or h is None:
            return
        if nombre not in u or fecha > u[nombre][0]:
            u[nombre] = (fecha, h)

    for x in hcp:
        pon(x.get('nombre'), x.get('fecha'), x.get('handicap'))
    for lista in tarjetas:
        for x in lista:
            pon(x.get('nombre'), x.get('fecha'), x.get('hcp'))
    return u


def jugadores(jug, ultimo, worker, temporada):
    salida = []
    for j in jug:
        if j.get('temporada') != temporada:
            continue
        if j.get('tipoParticipacion') == 'No':           # no juega esta temporada
            continue
        lic = j.get('licencia')
        u = worker.get(lic) or ultimo.get(j['nombre'])   # el Worker manda; los JSON son respaldo
        salida.append({'n': j['nombre'],
                       'l': lic,                         # para refrescar desde la app
                       'h': u[1] if u else None,
                       'f': u[0] if u else None})
    salida.sort(key=lambda p: p['n'])
    return salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(AQUI), 'cuartillos-golf-'))
    ap.add_argument('--url', action='store_true', help='leer de la web en vez del repo de al lado')
    ap.add_argument('--temporada', type=int, default=0, help='por defecto, la más reciente')
    ap.add_argument('--sin-worker', action='store_true', dest='sin_worker',
                    help='no consultar el Worker; solo los JSON del repo (datos más viejos)')
    ap.add_argument('--salida', default=os.path.join(AQUI, 'datos', 'cuartillos.json'))
    a = ap.parse_args()

    if not a.url and not os.path.isdir(os.path.join(a.repo, 'datos')):
        sys.exit('No encuentro %s/datos. Usa --repo o --url.' % a.repo)

    camp = carga('campos.json', a.repo, a.url)
    jug = carga('jugadores.json', a.repo, a.url)
    hcp = carga('handicaps.json', a.repo, a.url)

    temporada = a.temporada or max(j['temporada'] for j in jug)
    tarjetas = []
    for t in (temporada - 1, temporada):
        try:
            tarjetas.append(carga('tarjetas_%d.json' % t, a.repo, a.url))
        except Exception:
            pass                                          # esa temporada puede no existir
    socios = [j for j in jug if j.get('temporada') == temporada
              and j.get('tipoParticipacion') != 'No' and j.get('licencia')]
    worker = {} if a.sin_worker else del_worker([j['licencia'] for j in socios])
    if not a.sin_worker and len(worker) < len(socios):
        print('  aviso: el Worker respondió por %d de %d; el resto sale de los JSON'
              % (len(worker), len(socios)))
    cs, descartados = campos(camp)
    js = jugadores(jug, ultimo_handicap(hcp, tarjetas), worker, temporada)

    out = {'generado': date.today().isoformat(),
           'origen': 'aaguirre-nuv/cuartillos-golf-',
           'temporada': temporada,
           'campos': cs, 'jugadores': js}
    os.makedirs(os.path.dirname(a.salida), exist_ok=True)
    with open(a.salida, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))

    sin = [p['n'] for p in js if p['h'] is None]
    print('%s · %d KB' % (a.salida, os.path.getsize(a.salida) // 1024))
    print('  campos: %d (%d campos distintos)' % (len(cs), len({c['campo'] for c in cs})))
    if descartados:
        print('  descartados: %d' % len(descartados))
        for k, m in descartados[:10]:
            print('    - %s: %s' % (k, m))
    print('  jugadores de %d: %d · sin hándicap: %d' % (temporada, len(js), len(sin)))
    if sin:
        print('    ' + ', '.join(sin))
    fechas = [p['f'] for p in js if p['f']]
    if fechas:
        print('  hándicap más reciente: %s · más antiguo: %s' % (max(fechas), min(fechas)))


if __name__ == '__main__':
    main()
