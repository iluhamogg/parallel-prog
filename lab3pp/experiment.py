import argparse
import csv
import os
import platform
import re
import shlex
import statistics
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('--sizes', nargs='+', type=int, default=[200, 400, 800, 1200, 1600, 2000])
p.add_argument('--processes', nargs='+', type=int, default=[1, 2, 4, 8, 16])
p.add_argument('--repeats', type=int, default=3)
p.add_argument('--launcher', default='mpirun -np {p}')
p.add_argument('--exe', default='./matrix_mpi')
p.add_argument('--environment', required=True)
a = p.parse_args()
if min(a.sizes + a.processes + [a.repeats]) < 1 or 1 not in a.processes or '{p}' not in a.launcher:
    p.error('Positive values, one process and launcher placeholder {p} required')
os.chdir(Path(__file__).resolve().parent)
Path('results').mkdir(exist_ok=True)
env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
rows = []
fields = ['N', 'processes', 'time_sec', 'speedup', 'efficiency', 'samples_sec', 'verified']
for n in sorted(set(a.sizes)):
    subprocess.run([sys.executable, 'generate.py', str(n)], check=True)
    for count in sorted(set(a.processes)):
        samples = []
        for repeat in range(a.repeats):
            cmd = shlex.split(a.launcher.format(p=count)) + [a.exe, 'A.txt', 'B.txt', 'result.txt']
            r = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, universal_newlines=True, env=env)
            print(r.stdout, end='', flush=True)
            match = re.search(r'N=(\d+) processes=(\d+) time_sec=([0-9.]+)', r.stdout)
            if not match or int(match[1]) != n or int(match[2]) != count or float(match[3]) <= 0:
                raise RuntimeError('Invalid MPI measurement')
            subprocess.run([sys.executable, 'check.py'], check=True, env=env)
            samples.append(float(match[3]))
        sec = statistics.median(samples)
        if count == 1:
            base = sec
        rows.append(dict(N=n, processes=count, time_sec=sec, speedup=base/sec,
                         efficiency=100*base/sec/count, samples_sec=';'.join(map(str, samples)), verified='PASS'))
        with open('results/results.csv', 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader(); w.writerows(rows)
        print(n, count, sec, flush=True)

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
block = '\n## Результаты экспериментов\n\nСреда запуска: '+a.environment+'. ОС: '+platform.platform()+'.\n\n'
block += 'Повторений: '+str(a.repeats)+'. Время — медиана замеров.\n\n'
block += '| N | Процессы | Время, с | Ускорение | Эффективность, % | Проверка |\n|---:|---:|---:|---:|---:|:---:|\n'
for r in rows:
    block += '| {N} | {processes} | {time_sec:.6f} | {speedup:.3f} | {efficiency:.2f} | {verified} |\n'.format(**r)
block += '\n[Обработанные результаты и отдельные замеры (CSV)](results/results.csv)\n'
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
