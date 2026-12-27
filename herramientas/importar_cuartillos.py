#!/usr/bin/env python3
"""Trae de cuartillos-golf- lo que esta app necesita y lo deja en datos/cuartillos.json.

La app funciona sin cobertura, así que no puede depender de la red: aquí se
genera una instantánea pequeña que viaja en el repo. Dentro de la app hay un
botón para refrescarla cuando sí hay señal.

De campos.json salen las tarjetas oficiales (par y hándicap de cada hoyo,
valor de campo y slope por juego de barras). De jugadores.json, los socios de
la temporada. No se copia nada más: la licencia y el nombre completo se quedan
donde están.

El hándicap sale de DOS sitios, quedándose con la fecha más reciente:
handicaps.json tiene las actualizaciones federativas, pero lleva sin tocarse
desde el 2025-11-22, así que por sí solo da datos de hace más de un año. Las
tarjetas guardan el hándicap con el que cada uno jugó cada torneo (campo hcp),
y esas sí están al día. Con la temporada en curso y la anterior basta: sale lo
mismo que mirando las seis, y así la app puede refrescarlo sin bajarse 1,7 MB.

    python3 herramientas/importar_cuartillos.py                  # repo al lado
    python3 herramientas/importar_cuartillos.py --repo ../otro
    python3 herramientas/importar_cuartillos.py --url            # desde la web
"""
import argparse, json, os, sys, urllib.request
from datetime import date

WEB = 'https://aaguirre-nuv.github.io/cuartillos-golf-/datos/'
AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carga(nombre, repo, url):
    if url:
        with urllib.request.urlopen(WEB + nombre, timeout=30) as r:
            return json.loads(r.read().decode('utf-8'))
    with open(os.path.join(repo, 'datos', nombre), encoding='utf-8') as f:
        return json.load(f)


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


def jugadores(jug, ultimo, temporada):
    salida = []
    for j in jug:
        if j.get('temporada') != temporada:
            continue
        if j.get('tipoParticipacion') == 'No':           # no juega esta temporada
            continue
        u = ultimo.get(j['nombre'])
        salida.append({'n': j['nombre'],
                       'h': u[1] if u else None,
                       'f': u[0] if u else None})
    salida.sort(key=lambda p: p['n'])
    return salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(AQUI), 'cuartillos-golf-'))
    ap.add_argument('--url', action='store_true', help='leer de la web en vez del repo de al lado')
    ap.add_argument('--temporada', type=int, default=0, help='por defecto, la más reciente')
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
    cs, descartados = campos(camp)
    js = jugadores(jug, ultimo_handicap(hcp, tarjetas), temporada)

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
