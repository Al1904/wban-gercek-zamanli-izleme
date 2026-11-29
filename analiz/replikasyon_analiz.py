"""Replikasyon (RPL-UDP) kayıtlarından gecikme, PDR ve verim hesaplar.
Kullanım: python3 rep_analyze.py 24:rep24.txt 36:rep36.txt 48:rep48.txt"""
import re, sys, json, os, statistics as st
from collections import defaultdict
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'DejaVu Serif', 'font.size': 9})
OUT = os.environ.get('CIKTI', 'cikti')
os.makedirs(OUT, exist_ok=True)
IMG = OUT + '/'

def t2ms(s):
    s = s.strip()
    if re.fullmatch(r'\d+', s): return int(s)
    p = s.split(':'); sec = float(p[-1]); m = int(p[-2]) if len(p) > 1 else 0; h = int(p[-3]) if len(p) > 2 else 0
    return int(round((h * 3600 + m * 60 + sec) * 1000))

line_re = re.compile(r'^\s*([\d:.]+)\s+ID:(\d+)\s+(.*)$')
snd_re = re.compile(r'Sending request (\d+) to')
rcv_re = re.compile(r"Received request 'hello (\d+)' from fd00::212:74([0-9a-fA-F]{2})")

def analyze(path):
    sends = {}; recv = {}; root = None; tmax = 0; tmin = None
    for raw in open(path, encoding='utf-8', errors='ignore'):
        m = line_re.match(raw)
        if not m: continue
        t, mote, msg = t2ms(m.group(1)), int(m.group(2)), m.group(3)
        tmax = max(tmax, t)
        a = snd_re.search(msg)
        if a:
            sends[(mote, int(a.group(1)))] = t
            tmin = t if tmin is None else min(tmin, t); continue
        b = rcv_re.search(msg)
        if b:
            root = mote; key = (int(b.group(2), 16), int(b.group(1)))
            recv.setdefault(key, t)
    valid = {k: v for k, v in sends.items() if v < tmax - 2000}
    got = {k: recv[k] - v for k, v in valid.items() if k in recv and recv[k] >= v}
    delays = list(got.values())
    nbytes = sum(len(f'hello {k[1]}') for k in got)
    dur = (tmax - tmin) / 1000 if tmin is not None else 0
    pernode = defaultdict(list)
    for (n, _), d in got.items(): pernode[n].append(d)
    nodes_sent = len({k[0] for k in valid})
    return {'root': root, 'sent': len(valid), 'recv': len(got), 'pdr': 100 * len(got) / len(valid) if valid else 0,
            'mean': st.mean(delays) if delays else 0, 'median': st.median(delays) if delays else 0,
            'min': min(delays) if delays else 0, 'max': max(delays) if delays else 0,
            'thr': nbytes * 8 / dur if dur else 0, 'dur': dur, 'tmax': tmax / 1000, 'nodes_sent': nodes_sent,
            'pernode': {n: st.mean(v) for n, v in sorted(pernode.items())}}

res = {}
for arg in sys.argv[1:]:
    n, p = arg.split(':', 1)
    res[n] = analyze(p)
    r = res[n]; print(n, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k != 'pernode'})

S = sorted(res, key=int)
REF = {'24': {'mean': 37.51, 'thr': 142.51, 'pdr': 100.0}, '36': {'mean': 100.30, 'thr': 212.78, 'pdr': 99.99996}, '48': {'mean': 138.01, 'thr': 281.12, 'pdr': 99.99988}}
NOTSENT = {k: int(k) - res[k]['nodes_sent'] for k in S}
f = lambda x, d=1: f'{x:.{d}f}'.replace('.', ',')
# düğüm başına gecikme (24)
first = S[0]; pn = res[first]['pernode']
fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=200)
ax.bar([str(k) for k in pn], list(pn.values()), color='#7f7f7f', edgecolor='black', lw=0.6)
for i, v in enumerate(pn.values()): ax.text(i, v + 1, f(v), ha='center', fontsize=6.5)
ax.set_xlabel('Sensör düğümü'); ax.set_ylabel('Ortalama uçtan uca gecikme (ms)'); ax.grid(axis='y', lw=0.3)
ax.set_ylim(0, max(pn.values()) * 1.18)
plt.tight_layout(); plt.savefig(IMG + 'grafik_rep_dugum.png', facecolor='white'); plt.close()
# karşılaştırma grafikleri (bu çalışma / referans)
import numpy as np
for key, ylabel, fname, dec in [('mean', 'Ortalama uçtan uca gecikme (ms)', 'grafik_kars_gecikme.png', 1),
                                ('thr', 'Toplam uygulama verimi (bps)', 'grafik_kars_verim.png', 1),
                                ('pdr', 'Paket teslim oranı (%)', 'grafik_kars_pdr.png', 1)]:
    fig, ax = plt.subplots(figsize=(5.2, 3.2), dpi=200)
    x = np.arange(len(S)); w = 0.36
    a = [res[k][key] for k in S]; b = [REF[k][key] for k in S]
    ax.bar(x - w/2, a, w, label='Bu çalışma', color='#595959', edgecolor='black', lw=0.6)
    ax.bar(x + w/2, b, w, label='Bayraktar ve Ceken (2026)', color='#d9d9d9', edgecolor='black', lw=0.6, hatch='//')
    for xi, v in zip(x - w/2, a): ax.text(xi, v * 1.01, f(v, dec), ha='center', fontsize=6.5)
    for xi, v in zip(x + w/2, b): ax.text(xi, v * 1.01, f(v, dec), ha='center', fontsize=6.5)
    ax.set_xticks(x); ax.set_xticklabels([f'{k} düğüm' for k in S]); ax.set_ylabel(ylabel)
    top = max(a + b) * 1.25
    ax.set_ylim((50, 106) if key == 'pdr' else (0, top)); ax.grid(axis='y', lw=0.3)
    ax.legend(fontsize=7, loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=False)
    plt.tight_layout(); plt.savefig(IMG + fname, facecolor='white'); plt.close()

rows = [["Ölçüt"] + [f"{s} düğüm" for s in S],
        ["Simülasyon süresi (s)"] + [f(res[s]['tmax']) for s in S],
        ["Köke istek gönderebilen düğüm sayısı"] + [str(res[s]['nodes_sent']) for s in S],
        ["Ağa katılamayan düğüm sayısı"] + [str(NOTSENT[s]) for s in S],
        ["Gönderilen istek sayısı"] + [str(res[s]['sent']) for s in S],
        ["Köke ulaşan istek sayısı"] + [str(res[s]['recv']) for s in S],
        ["Paket teslim oranı (%)"] + [f(res[s]['pdr'], 2) for s in S],
        ["Ortalama gecikme (ms)"] + [f(res[s]['mean']) for s in S],
        ["Medyan gecikme (ms)"] + [f(res[s]['median']) for s in S],
        ["En büyük gecikme (ms)"] + [str(res[s]['max']) for s in S],
        ["Toplam uygulama verimi (bps)"] + [f(res[s]['thr'], 2) for s in S]]
w0 = 3304; wc = (8504 - w0) // len(S)
krows = [["Senaryo", "Gecikme (ms) bu çalışma", "Gecikme (ms) referans", "Verim (bps) bu çalışma", "Verim (bps) referans", "PDR (%) bu çalışma", "PDR (%) referans"]]
for k in S:
    krows.append([f"{k} düğüm", f(res[k]['mean']), f(REF[k]['mean'], 2), f(res[k]['thr'], 2), f(REF[k]['thr'], 2), f(res[k]['pdr'], 2), f(REF[k]['pdr'], 5) if k != '24' else '100,00000'])
r24, r36, r48 = res['24'], res['36'], res['48']
pn24 = list(pn.values())
rep_charts = [
  {'text': f"Yeniden kurulan 24, 36 ve 48 düğümlü senaryolar simülasyon zamanında yaklaşık 10 dakika çalıştırılmış ve düğüm çıktıları dosyaya kaydedilmiştir. Kayıtlarda istemci düğümlerin “Sending request” satırı, kök düğümün aynı istemciden aynı sıra numaralı isteği aldığını gösteren “Received request” satırıyla eşleştirilmiş ve aradaki süre uçtan uca gecikme olarak hesaplanmıştır. Kök düğüme ulaşan isteklerin uygulama verisi (“hello N” iletisi, 7–8 bayt) toplam süreye bölünerek toplam uygulama verimi bulunmuştur. İstemciler yaklaşık 10 saniyede bir istek göndermektedir. Elde edilen sonuçlar Çizelge 4.10'da verilmiştir.",
   'table': {'caption': "Çizelge 4.10. Yeniden kurulan senaryolarda ölçülen performans sonuçları", 'widths': [w0] + [wc] * len(S), 'rows': rows}},
  {'text': f"Kayıtlar incelendiğinde, üç senaryoda da yalnızca 15 sensör düğümünün kök düğüme istek gönderebildiği görülmüştür. Diğer düğümler (24 düğümlü senaryoda {NOTSENT['24']}, 36 düğümlüde {NOTSENT['36']}, 48 düğümlüde {NOTSENT['48']} düğüm) simülasyon boyunca RPL ağacına katılamamış ve “Not reachable yet” iletisi üretmiştir. Katılabilen düğüm sayısının her senaryoda aynı kalması, kök düğümün komşu ve yönlendirme tablolarının boyutundan kaynaklanan bir sınıra işaret etmektedir. Kullanılan Sky düğümlerinin belleği kısıtlı olduğundan Contiki-NG bu tabloları varsayılan olarak küçük boyutta tutmaktadır. Bu sınırın proje ayarlarıyla artırılması sonraki aşamada denenecektir."},
  {'text': f"24 düğümlü senaryoda düğüm başına ortalama uçtan uca gecikmeler Şekil 4.11'de gösterilmiştir. Düğümlerin ortalama gecikmeleri {f(min(pn24))} ile {f(max(pn24))} ms arasında değişmektedir. Referans çalışmanın aynı senaryosunda bu aralık 26,79–77,99 ms olarak bildirilmiştir (Bayraktar ve Ceken, 2026). Her iki çalışmada da düğümlerin büyük çoğunluğu benzer gecikmeye sahipken kök düğüme daha fazla atlamayla ulaşan az sayıda düğümün gecikmesi belirgin biçimde yüksektir.",
   'file': 'grafik_rep_dugum.png', 'w': 540, 'caption': "Şekil 4.11. 24 düğümlü senaryoda düğüm başına ortalama uçtan uca gecikme"},
  {'text': "Bu çalışmada ölçülen sonuçlar ile referans çalışmanın sonuçları Çizelge 4.11'de ve Şekil 4.12, Şekil 4.13 ve Şekil 4.14'te karşılaştırılmıştır.",
   'table': {'caption': "Çizelge 4.11. Yeniden kurulan senaryoların referans çalışma ile karşılaştırılması", 'widths': [1100, 1234, 1234, 1234, 1234, 1234, 1234], 'rows': krows}},
  {'text': f"Ortalama uçtan uca gecikme (Şekil 4.12) her iki çalışmada da düğüm sayısıyla birlikte artmıştır. Bu çalışmada gecikme 24 düğümde {f(r24['mean'])} ms, 36 düğümde {f(r36['mean'])} ms ve 48 düğümde {f(r48['mean'])} ms olarak ölçülmüştür. Referans çalışmada ise bu değerler sırasıyla 37,51, 100,30 ve 138,01 ms'dir. 24 ve 36 düğümlü senaryolarda iki çalışmanın sonuçları aynı büyüklüktedir. 48 düğümlü senaryodaki belirgin artış, ağa katılamayan çok sayıda düğümün sürekli yönlendirme denetim iletisi göndererek kanalı meşgul etmesi ve bazı düğümlerin yollarını kaybedip yeniden bulması sırasında paketlerin kuyrukta beklemesiyle açıklanabilir.",
   'file': 'grafik_kars_gecikme.png', 'w': 430, 'caption': "Şekil 4.12. Ortalama uçtan uca gecikmenin referans çalışma ile karşılaştırılması"},
  {'text': f"Toplam uygulama verimi (Şekil 4.13) referans çalışmada düğüm sayısıyla birlikte 142,51 bps'den 281,12 bps'ye yükselirken, bu çalışmada {f(r24['thr'], 2)} bps'den {f(r48['thr'], 2)} bps'ye düşmüştür. Bu farkın temel nedeni, referans çalışmada tüm düğümler veri üretirken bu çalışmada her senaryoda yalnızca 15 düğümün köke ulaşabilmesidir. Veri üreten düğüm sayısı sabit kaldığı halde kayıplar arttığından verim azalmıştır. Ayrıca iki çalışmada mesaj boyutu ve gönderim aralığı da farklıdır (6 bayt ve 8 s yerine 7–8 bayt ve yaklaşık 10 s).",
   'file': 'grafik_kars_verim.png', 'w': 430, 'caption': "Şekil 4.13. Toplam uygulama veriminin referans çalışma ile karşılaştırılması"},
  {'text': f"Paket teslim oranı (Şekil 4.14) referans çalışmada tüm senaryolarda %100'e çok yakın kalmıştır. Bu çalışmada ise 24 düğümde %{f(r24['pdr'], 2)} iken 36 düğümde %{f(r36['pdr'], 2)}'ye ve 48 düğümde %{f(r48['pdr'], 2)}'ye düşmüştür. Referans çalışmada kullanılan SDN-WISE denetleyicisinin yolları merkezi olarak yönetmesine karşın bu çalışmadaki RPL ağında yollar düğümler tarafından dağıtık olarak kurulmakta, ağ büyüdükçe yolların kararsızlaşması paket kaybını artırmaktadır. Ayrıca referans çalışmada ContikiMAC, bu çalışmada CSMA kullanılmıştır.",
   'file': 'grafik_kars_pdr.png', 'w': 430, 'caption': "Şekil 4.14. Paket teslim oranının referans çalışma ile karşılaştırılması (dikey eksen %50'den başlamaktadır)"},
]
stats = json.load(open(os.path.join(OUT, 'stats.json'))) if os.path.exists(os.path.join(OUT, 'stats.json')) else {}
stats['rep_charts'] = rep_charts; stats['rep_raw'] = res
json.dump(stats, open(os.path.join(OUT, 'stats.json'), 'w'), ensure_ascii=False, indent=1)
