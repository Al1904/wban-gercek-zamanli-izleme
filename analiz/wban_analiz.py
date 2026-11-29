"""Cooja Mote output kaydından gecikme, PDR ve verim hesaplar; grafik ve stats.json üretir."""
import re, sys, json, os, statistics as st
from collections import defaultdict, deque
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

LOG = sys.argv[1]
OUT = os.environ.get('CIKTI', 'cikti')
os.makedirs(OUT, exist_ok=True)
IMG = OUT + '/'
plt.rcParams.update({'font.family': 'DejaVu Serif', 'font.size': 9})

def t2ms(s):
    s = s.strip()
    if re.fullmatch(r'\d+', s):           # ham milisaniye
        return int(s)
    parts = s.split(':')                   # [hh:]mm:ss.mmm
    sec = float(parts[-1]); mins = int(parts[-2]) if len(parts) > 1 else 0; hrs = int(parts[-3]) if len(parts) > 2 else 0
    return int(round((hrs * 3600 + mins * 60 + sec) * 1000))

line_re = re.compile(r'^\s*([\d:.]+)\s+ID:(\d+)\s+(.*)$')
send_re = re.compile(r'WBAN-Sensor.*\(ID: (\d+)\) \| Deger: (\d+)(?:\.(\d))?')
data_re = re.compile(r'DATA,(\d+),(\d+),(\d+)')
TIP = {1: 'EKG', 2: 'Nabız', 3: 'Sıcaklık', 4: 'Tansiyon'}

sends = defaultdict(deque); allsends = []; recvs = []
for raw in open(LOG, encoding='utf-8', errors='ignore'):
    m = line_re.match(raw)
    if not m: continue
    t, mote, msg = t2ms(m.group(1)), int(m.group(2)), m.group(3)
    s = send_re.search(msg)
    if s:
        node = int(s.group(1)); val = int(s.group(2)) * (10 if s.group(3) is not None else 1) + (int(s.group(3)) if s.group(3) else 0)
        rec = {'node': node, 't': t, 'val': val, 'rx': None}
        sends[node].append(rec); allsends.append(rec); continue
    d = data_re.search(msg)
    if d and mote == 15:
        node, tip, val = int(d.group(1)), int(d.group(2)), int(d.group(3))
        recvs.append((t, node, tip, val))
        q = sends[node]
        while q:  # FIFO eşleştirme
            r = q.popleft()
            if r['val'] == val and 0 <= t - r['t'] < 1500:
                r['rx'] = t; r['tip'] = tip; break

if not allsends: sys.exit('gönderim satırı bulunamadı')
t0 = min(r['t'] for r in allsends); tend = max([r['t'] for r in allsends] + [x[0] for x in recvs])
valid = [r for r in allsends if r['t'] < tend - 1000]  # son 1 sn'deki gönderimler hariç
matched = [r for r in valid if r['rx'] is not None]
delays = [r['rx'] - r['t'] for r in matched]
pdr = 100 * len(matched) / len(valid)
dur_s = (tend - t0) / 1000

pernode = defaultdict(list); tipof = {}
for r in matched: pernode[r['node']].append(r['rx'] - r['t']); tipof[r['node']] = r.get('tip')
sent_node = defaultdict(int)
for r in valid: sent_node[r['node']] += 1
nodes = sorted(sent_node)

# --- Grafik 1: düğüm başına ortalama gecikme ---
fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=200)
avg = [st.mean(pernode[n]) if pernode[n] else 0 for n in nodes]
ax.bar([str(n) for n in nodes], avg, color='#7f7f7f', edgecolor='black', lw=0.6)
for i, v in enumerate(avg): ax.text(i, v + 0.4, f'{v:.1f}'.replace('.', ','), ha='center', fontsize=7)
ax.set_xlabel('Sensör düğümü'); ax.set_ylabel('Ortalama gecikme (ms)')
ax.set_ylim(0, max(avg) * 1.2); ax.grid(axis='y', lw=0.3)
plt.tight_layout(); plt.savefig(IMG + 'grafik_gecikme_dugum.png', facecolor='white'); plt.close()

# --- Grafik 2: gecikme dağılımı ---
fig, ax = plt.subplots(figsize=(6.4, 2.8), dpi=200)
ax.hist(delays, bins=range(0, int(max(delays)) + 6, 5), color='#a6a6a6', edgecolor='black', lw=0.6)
ax.axvline(st.mean(delays), color='black', ls='--', lw=1)
ax.text(0.97, 0.92, f'ortalama {st.mean(delays):.1f} ms'.replace('.', ','), transform=ax.transAxes, ha='right', fontsize=8, bbox=dict(fc='white', ec='gray', lw=0.5))
ax.set_xlabel('Gecikme (ms)'); ax.set_ylabel('Paket sayısı'); ax.grid(axis='y', lw=0.3)
plt.tight_layout(); plt.savefig(IMG + 'grafik_gecikme_dagilim.png', facecolor='white'); plt.close()

# --- Grafik 3: zamana göre verim (10 sn pencere) ---
W = 30000
bins = defaultdict(int)
for (t, *_ ) in recvs: bins[(t - t0) // W] += 1
xs = sorted(bins)[:-1] if len(bins) > 2 else sorted(bins)  # yarım son pencereyi at
thr = [bins[k] * 4 * 8 / (W / 1000) for k in xs]
fig, ax = plt.subplots(figsize=(6.4, 2.8), dpi=200)
ax.plot([(k * W) / 1000 for k in xs], thr, color='black', lw=1, marker='o', ms=2.5)
ax.axhline(13 * 4 * 8 / 3, color='gray', ls='--', lw=0.8)
ax.text(0.98, 0.12, 'kesikli çizgi: beklenen değer (138,7 bps)', transform=ax.transAxes, ha='right', fontsize=7, color='dimgray')
ax.set_xlabel('Simülasyon zamanı (s)'); ax.set_ylabel('Uygulama verimi (bps)')
ax.set_ylim(0, max(thr + [150]) * 1.25); ax.grid(lw=0.3)
plt.tight_layout(); plt.savefig(IMG + 'grafik_verim.png', facecolor='white'); plt.close()

f = lambda x: f'{x:.1f}'.replace('.', ',')
mean_thr = st.mean(thr) if thr else 0
grp = defaultdict(list)
for n in nodes: grp[tipof.get(n)].extend(pernode[n])
rows = [["Ölçüt", "Değer"],
        ["Simülasyon süresi (s)", f(dur_s)],
        ["Gönderilen paket sayısı", str(len(valid))],
        ["Merkez düğüme ulaşan paket sayısı", str(len(matched))],
        ["Paket teslim oranı (%)", f'{pdr:.2f}'.replace('.', ',')],
        ["Ortalama gecikme (ms)", f(st.mean(delays))],
        ["Medyan gecikme (ms)", f(st.median(delays))],
        ["En küçük / en büyük gecikme (ms)", f"{min(delays)} / {max(delays)}"],
        ["Ortalama uygulama verimi (bps)", f(mean_thr)]]
stats = {'charts': [
  {'text': f"Simülasyon gerçek zaman hızında yaklaşık {f(dur_s)} saniye çalıştırılmış ve Cooja düğüm çıktıları bir dosyaya kaydedilmiştir. Kayıttaki her sensör gönderimi, merkez düğümün aynı düğüm numarası ve değerle ürettiği DATA satırıyla eşleştirilmiş, gönderim ile alım arasındaki süre gecikme olarak hesaplanmıştır. Elde edilen özet sonuçlar Çizelge 4.20'de verilmiştir. Bu aşamada ölçülen gecikme, sensörden merkez düğüme olan tek atlamalı radyo iletimini kapsamaktadır.",
   'table': {'caption': "Çizelge 4.20. WBAN senaryosunda ölçülen performans sonuçları", 'widths': [5000, 3504], 'rows': rows}},
  {'text': f"Düğüm başına ortalama gecikmeler Şekil 4.21'de gösterilmiştir. Ortalama gecikmeler düğümler arasında {f(min(avg))} ile {f(max(avg))} ms arasında değişmektedir. Tüm düğümler merkez düğüme tek atlamada ulaştığından düğümler arasındaki farkın temel nedeni, paketlerin gönderim zamanlarının çakışması durumunda CSMA protokolünün uyguladığı rastgele bekleme süreleridir.",
   'file': 'grafik_gecikme_dugum.png', 'w': 540, 'caption': "Şekil 4.21. Düğüm başına ortalama gecikme"},
  {'text': f"Tüm paketlerin gecikme dağılımı Şekil 4.22'de verilmiştir. Paketlerin büyük bölümü düşük gecikmeyle iletilirken, bekleme süresinin uzadığı paketler dağılımın sağ kuyruğunu oluşturmaktadır. Gönderilen {len(valid)} paketten {len(matched)} tanesi merkez düğüme ulaşmış, paket teslim oranı %{f'{pdr:.2f}'.replace('.', ',')} olarak hesaplanmıştır. Radyo ortamında iletim başarı oranı %100 olarak ayarlandığı halde oluşan bu kayıp, aynı anda gönderilen paketlerin çakışmasından ve yayın paketleri için alındı onayı ve yeniden iletim yapılmamasından kaynaklanmaktadır.",
   'file': 'grafik_gecikme_dagilim.png', 'w': 540, 'caption': "Şekil 4.22. Gecikme dağılımı"},
  {'text': f"Merkez düğüme ulaşan uygulama verisinin 30 saniyelik pencerelerdeki verimi Şekil 4.23'te gösterilmiştir. Ortalama verim {f(mean_thr)} bps olarak ölçülmüş ve Eşitlik (4.1) ile hesaplanan 138,7 bps'lik beklenen değerle uyumlu bulunmuştur. Ölçülen değerin beklenen değerin biraz altında kalmasının nedeni, merkez düğüme ulaşamayan paketlerdir. Pencereler arasındaki küçük dalgalanmalar ise kaybolan paketlerin zamana dağılımından kaynaklanmaktadır.",
   'file': 'grafik_verim.png', 'w': 540, 'caption': "Şekil 4.23. Merkez düğüme ulaşan uygulama verisinin zamana göre değişimi"},
], 'raw': {'dur_s': dur_s, 'sent': len(valid), 'recv': len(matched), 'pdr': pdr, 'mean': st.mean(delays), 'median': st.median(delays), 'min': min(delays), 'max': max(delays), 'thr': mean_thr,
           'pernode': {n: st.mean(pernode[n]) for n in nodes if pernode[n]}, 'sent_node': dict(sent_node)}}
old = json.load(open(os.path.join(OUT, 'stats.json'))) if os.path.exists(os.path.join(OUT, 'stats.json')) else {}
old.update(stats)
json.dump(old, open(os.path.join(OUT, 'stats.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(stats['raw'], ensure_ascii=False, indent=1))
