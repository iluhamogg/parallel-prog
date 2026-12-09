import argparse
import csv
import os
import platform
import statistics
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('--environment', default='Суперкомпьютер Сергей Королёв; Intel MPI 5.1.3; SLURM; см. results/environment.txt')
a = p.parse_args()
a.sizes = [200, 400, 800, 1200, 1600, 2000]
a.processes = [1, 2, 4, 8, 16]
a.repeats = 3
os.chdir(Path(__file__).resolve().parent)
os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
import numpy as np

def read_matrix(path, n):
    with open(path, encoding='utf-8') as f:
        if int(f.readline()) != n:
            raise ValueError('Invalid matrix size')
        m = np.loadtxt(f, ndmin=2)
    if m.shape != (n, n):
        raise ValueError('Invalid matrix shape')
    return m

with open('results/raw.csv', newline='') as f:
    raw = list(csv.DictReader(f))
expected_keys = {(n,p,r) for n in a.sizes for p in a.processes for r in range(1,4)}
measurements = {(int(r['N']),int(r['processes']),int(r['repeat'])):float(r['time_sec']) for r in raw}
if len(raw) != 90 or set(measurements) != expected_keys or not all(np.isfinite(t) and t > 0 for t in measurements.values()):
    raise RuntimeError('Incomplete or invalid measurements')
rows = []
for n in a.sizes:
    folder = Path('results') / str(n)
    expected = read_matrix(folder/'A.txt', n) @ read_matrix(folder/'B.txt', n)
    base = statistics.median(measurements[n,1,r] for r in range(1,4))
    for count in a.processes:
        samples = []
        for repeat in range(1,4):
            actual = read_matrix(folder / ('result_{}_{}.txt'.format(count,repeat)), n)
            if not np.allclose(expected, actual, rtol=1e-9, atol=1e-7):
                raise RuntimeError('Verification failed: {}, {}, {}'.format(n,count,repeat))
            samples.append(measurements[n,count,repeat])
            print(n,count,repeat,'PASS',flush=True)
        sec = statistics.median(samples)
        rows.append(dict(N=n, processes=count, time_sec=sec, speedup=base/sec,
                         efficiency=100*base/sec/count, samples_sec=';'.join(map(str,samples)), verified='PASS'))
with open('results/results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
for field, label in [('time_sec', 'Time (s)'), ('speedup', 'Speedup'), ('efficiency', 'Efficiency (%)')]:
    plt.figure(figsize=(8, 5))
    for count in sorted(set(a.processes)):
        group = [r for r in rows if r['processes'] == count]
        plt.plot([r['N'] for r in group], [r[field] for r in group], marker='o', label=str(count)+' processes')
    plt.xlabel('Matrix size N'); plt.ylabel(label); plt.grid(alpha=.3); plt.legend(); plt.tight_layout()
    plt.savefig('results/'+field+'.png', dpi=150); plt.close()
block = '\n## Результаты экспериментов\n\nСреда запуска: '+a.environment+'. ОС обработки: '+platform.platform()+'.\n\n'
block += 'Повторений: '+str(a.repeats)+'. Время — медиана замеров.\n\n'
block += '| N | Процессы | Время, с | Ускорение | Эффективность, % | Проверка |\n|---:|---:|---:|---:|---:|:---:|\n'
for r in rows:
    block += '| {N} | {processes} | {time_sec:.6f} | {speedup:.3f} | {efficiency:.2f} | {verified} |\n'.format(**r)
block += '\n[Все отдельные замеры (CSV)](results/raw.csv)\n\n[Обработанные результаты (CSV)](results/results.csv)\n'
for field in ['time_sec', 'speedup', 'efficiency']:
    block += '\n!['+field+'](results/'+field+'.png)\n'
block += '\n## Выводы\n\n'
for n in sorted(set(a.sizes)):
    best = min((r for r in rows if r['N']==n), key=lambda r:r['time_sec'])
    block += '- N={N}: минимальное время {time_sec:.6f} с при {processes} процессах, ускорение {speedup:.2f}, эффективность {efficiency:.2f}%.\n'.format(**best)
block += '\nВсе вычисленные матрицы совпали с результатами NumPy. Время включает обмен данными MPI; влияние обменов и распределения нагрузки следует учитывать при сравнении ускорения.\n'
f = Path('README.md')
s = f.read_text(encoding='utf-8')
f.write_text(s.split('<!-- RESULTS START -->')[0]+'<!-- RESULTS START -->\n'+block+'<!-- RESULTS END -->\n', encoding='utf-8')
print('Completed. See README.md and results.', flush=True)
