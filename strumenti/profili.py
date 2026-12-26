"""Genera i profili nominali del simulatore. Uso: profili.py letture.json cartella_uscita"""
import json, sys
from pathlib import Path

L = json.load(open(sys.argv[1])); FUORI = Path(sys.argv[2])
pulisci = lambda q: [[round(a, 1), round(b, 3)] for a, b in q]
prop = lambda q: [[a, round(min(1, b / .971), 3)] for a, b in q]
V = lambda e, i, n=None: {k: v for k, v in dict(esterno=e, interno=i, nome=n).items() if v}
B, N = 'booster', 'nave'
SALITA = dict(sx=V('motori:booster', 'assetto:booster'), dx=V('quota:nave', 'velocita:nave'))
fuori = lambda **k: k

vs, qs = L['vel_salita'], L['quota_salita']
starship = dict(
    id='starship', missione='STARSHIP FLIGHT 16', separazione=140.4,
    nota="Forma ricavata dalle letture del replay di Starship Flight 16; la quota della nave tra T+140 e T+400 non compare nel webcast ed è ipotizzata. Assetto, traccia a terra, rientro e deploy sono nominali.",
    veicolo=dict(
        booster=dict(motori='super-heavy', sagoma='super-heavy', pila='pila-starship', vMax=8000, qMax=96),
        nave=dict(motori='starship', sagoma='starship', vMax=27300, qMax=250)),
    eventi=[dict(id=i, nome=n, t=t) for i, n, t in [
        ('liftoff', 'LIFTOFF', 0), ('maxq', 'MAX Q', 62), ('sep', 'STAGE SEP', 138.6), ('booster', 'SUPER HEAVY LANDING', 390), ('seco', 'SECO', 488),
        ('insert', 'ORBITAL INSERTION', 1556), ('deploy', 'PAYLOAD DEPLOY', 2087), ('entry', 'ENTRY', 79801), ('trans', 'TRANSONIC', 80947), ('flip', 'LANDING BURN', 81111), ('catch', 'SHIP CATCH', 81129)]],
    booster=dict(
        velocita=pulisci([[-60, 0], *vs, [141, 5822], [150, 5300], [165, 3700], [180, 2350], *L['vel_booster'], [345.4, 3648], [355, 2750], [365, 1450], [371, 640], [378, 240], [384, 60], [389, 0]]),
        quota=pulisci([[-60, .1], *qs, [150, 64], [165, 74], [180, 82], *L['quota_booster'], [345.4, 17], [355, 9.2], [365, 3.4], [372, 1.2], [380, .4], [389, .1]]),
        propellente=prop(L['prop_b']),
        angolo=[[-60, 0], [8, 0], [20, 6], [45, 19], [70, 33], [100, 46], [142, 57], [143.5, 55], [147.5, -40], [151, -94], [192, -94], [345, 0]],
        motori=[[-60, [0, 0, 0]], [-2.6, [3, 0, 0]], [-2.1, [3, 10, 0]], [-1.5, [3, 10, 20]], [138.2, [3, [2, 7], 20]], [139, [3, [2, 7], 0]], [147, [3, 10, 0]], [147.8, [3, 10, 20]],
                [159.7, [3, 10, 0]], [169.7, [3, 0, 0]], [183, [0, 0, 0]], [367.2, [3, 10, 0]], [372.9, [3, [2, 5, 9], 0]], [386.7, [3, 0, 0]], [389.7, [0, 0, 0]]],
        braccia=[[345, 0], [376, 0], [383, .45], [388, .95], [391, 1]], rientro=[[300, 366]]),
    nave=dict(
        velocita=pulisci([[-60, 0], *vs, *L['vel_nave'], [1556, 26380], [1576, 26610], [79600, 26560], [79801, 26700], [80200, 25200], [80500, 17500], [80750, 8200], [80947, 1235], [80987, 1000], [81100, 330], [81114, 250], [81126, 20], [81129, 0]]),
        quota=pulisci([[-60, .1], *qs, [150, 66], [180, 92], [220, 121], [260, 140], [300, 151], [345, 157], [380, 158.5], *L['quota_nave'], [1500, 268], [1700, 275], [79300, 270], [79801, 120], [80200, 82], [80500, 66], [80750, 45], [80947, 21], [80987, 17], [81100, 1.6], [81111, .8], [81120, .3], [81129, .1]]),
        propellente=[[-60, 1], [140, 1], *prop(L['prop_n'][1:]), [487, .03], [1556, .03], [1576, .02], [81111, .02], [81129, 0]],
        angolo=[[-60, 0], [8, 0], [20, 6], [45, 19], [70, 33], [100, 46], [142, 57], [230, 72], [400, 64], [440, 47], [470, 90], [488, 116], [515, 118], [1200, 92], [79700, 92], [79900, 62], [80900, 66], [81108, 88], [81115, 6], [81129, 0]],
        motori=[[-60, [0, 0]], [141.6, [0, 3]], [142.4, [3, 3]], [487.5, [0, 0]], [1556, [1, 0]], [1576, [0, 0]], [81111, [3, 0]], [81122, [2, 0]], [81129.4, [0, 0]]],
        braccia=[[81105, 0], [81116, 0], [81124, .5], [81130, 1]], rientro=[[79801, 80940]]),
    carico=dict(totale=60, da=2105, ogni=40), salita=[[0, 25.997, -97.157], [140, 26.0, -96.4], [300, 25.6, -92.5], [488, 24.6, -84], [515, 24.4, -82.5]],
    orbita=dict(t0=515, lat=24.4, lon=-82.5, azimut=98, periodo=5310),
    viste=[
        fuori(t=-1e9, orologio='angolo'), fuori(t=-28.3), fuori(t=-8.6, **SALITA),
        fuori(t=139.6, sx=SALITA['sx'], dx=V('motori:nave', 'velocita:nave')),
        fuori(t=191.6, sx=V('velocita:booster', 'quota:booster', 'SUPER HEAVY'), dx=V('motori:nave', 'velocita:nave', 'STARSHIP')),
        fuori(t=345.4, sx=V('motori:booster', 'braccia:booster', 'SUPER HEAVY'), dx=V('motori:nave', 'velocita:nave', 'STARSHIP')),
        fuori(t=399.5, sx=V('velocita:nave', 'quota:nave'), dx=V('motori:nave', 'assetto:nave')),
        fuori(t=490, sx=V('velocita:nave', 'quota:nave'), dx=V('globo:nave', 'assetto:nave')),
        fuori(t=2087, sx=V('velocita:nave', 'carico:nave'), dx=V('globo:nave', 'assetto:nave')),
        fuori(t=4510, sx=V('velocita:nave', 'quota:nave'), dx=V('globo:nave', 'assetto:nave')),
        fuori(t=81095, sx=V('velocita:nave', 'quota:nave'), dx=V('motori:nave', 'assetto:nave')),
        fuori(t=81114.5, sx=V('velocita:nave', 'quota:nave'), dx=V('motori:nave', 'braccia:nave'))])
# esterno a sinistra e' il quadrante vicino al bordo; velocita' e' esterna a sinistra e interna a destra, come nel webcast


def falcon(id_, missione, vb, motori_b, motori_salita, sep, meco, disc, atterra, vq, coste, estra=()):
    sal = [[-60, 0], [0, 0], [20, 330], [45, 880], [72, 1750], [100, 3400], [125, 5700], [meco, vq[0]]]
    sq = [[-60, .1], [0, .1], [20, .9], [45, 5], [72, 13], [100, 29], [125, 48], [meco, vq[1]]]
    b0, b1 = disc
    return dict(
        id=id_, missione=missione, separazione=sep, nota='Profilo nominale disegnato a mano su valori tipici: non viene da un lancio reale.',
        veicolo=dict(booster=vb, nave=dict(motori='mvac', sagoma='secondo-stadio', vMax=28000, qMax=250)),
        eventi=[dict(id=i, nome=n, t=t) for i, n, t in [('liftoff', 'LIFTOFF', 0), ('maxq', 'MAX Q', 72), ('sep', 'STAGE SEP', sep), ('entry', 'ENTRY BURN', b0), ('landing', 'LANDING', atterra), ('seco', 'SECO', 515), ('deploy', 'PAYLOAD DEPLOY', 900)]],
        booster=dict(
            velocita=[*sal, [sep + 30, vq[0] * .94], [(sep + b0) / 2, vq[0] * .82], [b0, vq[0] * .98], [b1, vq[0] * .62], [b1 + 40, vq[0] * .32], [atterra - 25, 1150], [atterra - 8, 260], [atterra, 0]],
            quota=[*sq, [sep + 40, vq[1] * 1.45], [(sep + b0) / 2 - 10, vq[1] * 1.75], [b0, vq[1] * .85], [b1, vq[1] * .5], [b1 + 40, 14], [atterra - 25, 3.2], [atterra - 8, .3], [atterra, 0]],
            propellente=[[-60, 1], [0, 1], [meco, .11], [b0, .1], [b1, .05], [atterra - 25, .05], [atterra, .01]],
            angolo=[[-60, 0], [10, 0], [45, 22], [72, 36], [meco, 62], [sep, 63], [sep + 25, 150], [b0 - 20, 24], [b1, 18], [atterra - 25, 5], [atterra, 0]],
            motori=motori_b, zampe=[[atterra - 11, 0], [atterra - 7, 1]], rientro=[[b1 - 5, b1 + 55]]),
        nave=dict(
            velocita=[*sal, [sep + 10, vq[0] * .985], [240, 9800], [320, 13600], [400, 18900], [460, 23600], [515, 27050], [900, 27000]],
            quota=[*sq, [sep + 40, 95], [240, 128], [320, 151], [400, 155], [515, 158], [900, 166]],
            propellente=[[-60, 1], [sep + 7, 1], [515, .04], [900, .04]],
            angolo=[[-60, 0], [10, 0], [45, 22], [72, 36], [meco, 62], [sep, 63], [260, 78], [515, 91], [900, 93]],
            motori=[[-60, [0]], [sep + 7, [1]], [515, [0]]]),
        carico=dict(totale=motori_salita, da=900, ogni=1.2), salita=coste, orbita=dict(t0=515, lat=coste[-1][1], lon=coste[-1][2], azimut=58, periodo=5400),
        viste=[fuori(t=-1e9, orologio='angolo'), fuori(t=-28.3), fuori(t=-8.6, **SALITA),
               fuori(t=sep + 4, sx=SALITA['sx'], dx=V('motori:nave', 'velocita:nave')),
               fuori(t=sep + 32, sx=V('velocita:booster', 'quota:booster', vb['nome']), dx=V('motori:nave', 'velocita:nave', 'STAGE 2')),
               fuori(t=atterra - 38, sx=V('motori:booster', 'assetto:booster', vb['nome']), dx=V('motori:nave', 'velocita:nave', 'STAGE 2')),
               fuori(t=atterra + 9, sx=V('velocita:nave', 'quota:nave'), dx=V('motori:nave', 'assetto:nave')),
               fuori(t=520, sx=V('velocita:nave', 'quota:nave'), dx=V('globo:nave', 'assetto:nave')),
               fuori(t=900, sx=V('velocita:nave', 'carico:nave'), dx=V('globo:nave', 'assetto:nave'))])


cape = [[0, 28.6, -80.6], [150, 28.9, -80.1], [515, 34.5, -69.5]]
f9 = falcon('falcon-9', 'FALCON 9 · STARLINK', dict(motori='falcon-9', sagoma='falcon-9', pila='pila-falcon-9', nome='STAGE 1', vMax=9000, qMax=130),
            [[-60, [0, 0]], [-2.6, [1, 8]], [145, [0, 0]], [367, [1, [2, 6]]], [393, [0, 0]], [479, [1, 0]], [504, [0, 0]]], 24, 149, 145, (367, 393), 504, (8150, 66), cape)
fh = falcon('falcon-heavy', 'FALCON HEAVY', dict(motori='falcon-heavy', sagoma='falcon-9', pila='pila-falcon-heavy', laterali=[153, 'pila-falcon-9'], nome='CORE', vMax=11000, qMax=150),
            [[-60, [0, 0, 0]], [-3.2, [0, 9, 9]], [-2.6, [9, 9, 9]], [150, [9, 0, 0]], [153, [9, None, None]], [186, [0, None, None]], [410, [3, None, None]], [430, [0, None, None]], [478, [1, None, None]], [504, [0, None, None]]],
            1, 190, 186, (410, 430), 504, (10300, 92), cape)
# Falcon 9: disposizione dei quadranti e nomi degli eventi presi dal replay di Amazon Leo LF-04
VQ = lambda s, n=None: V(f'velocita:{s}', f'quota:{s}', n)
GM, MV, QV = V('motori:booster', 'gforza:booster'), V('motori:nave', 'velocita:nave', 'STAGE 2'), V('quota:nave', 'velocita:nave', 'STAGE 2')
MQ = V('motori:booster', 'quota:booster', 'STAGE 1')
f9['viste'] = [fuori(t=-1e9, orologio='angolo'), fuori(t=-57), fuori(t=-8.6, sx=VQ(B), dx=GM), fuori(t=152, sx=VQ(B, 'STAGE 1'), dx=MV), fuori(t=162.6, sx=VQ(B, 'STAGE 1'), dx=QV),
               fuori(t=364.6, sx=MQ, dx=QV), fuori(t=396, sx=VQ(B, 'STAGE 1'), dx=QV), fuori(t=468.5, sx=MQ, dx=QV), fuori(t=508, sx=VQ(N), dx=V('globo:nave', 'assetto:nave'))]
f9['eventi'][0:0] = [dict(id='strongback', nome='STRONGBACK RETRACT', t=-267), dict(id='startup', nome='STARTUP', t=-59)]
for e in f9['eventi']:
    if e['id'] == 'maxq': e['t'] = 74
    if e['id'] == 'landing': e.update(nome='LANDING BURN', t=479)
for p in (starship, f9, fh):
    (FUORI / f"{p['id']}.json").write_text(json.dumps(p, ensure_ascii=False, separators=(',', ':')) + '\n')
    for s in (B, N):
        for k, q in p[s].items():
            if q and isinstance(q[0], list) and k != 'rientro':
                assert all(a[0] < b[0] for a, b in zip(q, q[1:])), (p['id'], s, k, [(a, b) for a, b in zip(q, q[1:]) if a[0] >= b[0]])
