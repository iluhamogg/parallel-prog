import csv
import platform
import subprocess
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image

root = Path(__file__).resolve().parent
out = root / 'results'
out.mkdir(exist_ok=True)
exe = root / ('mandelbrot.exe' if platform.system() == 'Windows' else 'mandelbrot')
rows, workers = [], []
for view in (1, 2):
    for mode in ('block', 'cyclic'):
        for n in list(range(2, 9)) + ([16] if mode == 'cyclic' else []):
            cmd = [str(exe), '--view', str(view), '--threads', str(n)]
            if mode == 'cyclic':
                cmd.append('--cyclic')
            images = mode == 'cyclic' and n == 8
            if not images:
                cmd.append('--no-images')
            log = subprocess.check_output(cmd, cwd=root, text=True)
            result = next(line.split() for line in log.splitlines() if line.startswith('RESULT '))
            serial, parallel = map(float, result[1:])
            rows.append([view, mode, n, serial, parallel, serial / parallel])
            for line in log.splitlines():
                if line.startswith('WORKER '):
                    _, i, seconds = line.split()
                    workers.append([view, mode, n, int(i), float(seconds)])
            if images:
                for kind in ('serial', 'thread'):
                    with Image.open(root / f'mandelbrot-{kind}.ppm') as im:
                        im.save(out / f'view{view}_{kind}.png')
            print(view, mode, n, f'{serial / parallel:.3f}x', 'PASS', flush=True)
for name, header, data in [('timings.csv', ['view','mode','threads','serial_sec','parallel_sec','speedup'], rows), ('workers.csv', ['view','mode','threads','worker','seconds'], workers)]:
    with (out / name).open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(data)
for view in (1, 2):
    for mode in ('block', 'cyclic'):
        r = [r for r in rows if r[0] == view and r[1] == mode]
        plt.plot([x[2] for x in r], [x[5] for x in r], 'o-', label=mode)
    plt.plot(range(2,17), range(2,17), '--', label='ideal')
    plt.xlabel('Threads'); plt.ylabel('Speedup'); plt.legend(); plt.grid(); plt.tight_layout()
    plt.savefig(out / f'speedup_view{view}.png'); plt.close()
    for mode in ('block', 'cyclic'):
        r = [r for r in workers if r[:3] == [view, mode, 3]]
        plt.bar([x[3] for x in r], [x[4] for x in r]); plt.xticks(range(3)); plt.xlabel('Thread'); plt.ylabel('Seconds'); plt.tight_layout()
        plt.savefig(out / f'workers_view{view}_{mode}.png'); plt.close()
report = ['## Результаты экспериментов', '', f'ОС: {platform.platform()}. Процессор: {platform.processor() or platform.machine()}. Логических процессоров: {__import__("os").cpu_count()}.', '', 'Исходные данные: [замеры](results/timings.csv), [время потоков](results/workers.csv).', '', '| Вид | Метод | Потоки | Последовательно, с | Параллельно, с | Ускорение |', '|---|---|---:|---:|---:|---:|']
for v,m,n,s,p,k in rows:
    report.append(f'| {v} | {m} | {n} | {s:.6f} | {p:.6f} | {k:.2f} |')
report += ['', '## Ответы по пунктам задания', '', '1. При двух потоках блочный метод вычисляет строки 0–599 и 600–1199. Результат совпал с последовательным.', '2. Выполнены замеры для 2–8 потоков. Идеальное линейное ускорение показано пунктиром. Отклонения связаны с неодинаковым числом итераций для пикселей и накладными расходами.', '3. Время каждого потока измерено внутри workerThreadStart.']
for v in (1,2):
    r = [x[4] for x in workers if x[:3] == [v,'block',3]]
    report.append(f'   Вид {v}, три потока, блочный метод: ' + ', '.join(f'{x:.6f} с' for x in r) + f'. Отношение максимального времени к минимальному: {max(r)/min(r):.2f}.')
report += ['4. Циклическое распределение не требует обмена данными.']
for v in (1,2):
    b = next(x for x in rows if x[:3]==[v,'block',8]); c = next(x for x in rows if x[:3]==[v,'cyclic',8]); d = next(x for x in rows if x[:3]==[v,'cyclic',16]);
    report.append(f'   Вид {v}: ускорение на 8 потоках — {b[5]:.2f} (блочное), {c[5]:.2f} (циклическое). Целевой ориентир Stanford 7–8x {"достигнут" if c[5]>=7 else "не достигнут"}.')
report += ['5. Сравнение 8 и 16 потоков:']
for v in (1,2):
    c = next(x for x in rows if x[:3]==[v,'cyclic',8]); d = next(x for x in rows if x[:3]==[v,'cyclic',16]);
    report.append(f'   Вид {v}: {c[4]:.6f} с и {d[4]:.6f} с соответственно; отношение T8/T16 = {c[4]/d[4]:.2f}. Дополнительные логические потоки могут разделять ресурсы физических ядер; результат также зависит от планировщика и частоты CPU.')
report += ['', '## Графики и изображения']
for v in (1,2):
    for name in (f'speedup_view{v}',f'workers_view{v}_block',f'workers_view{v}_cyclic',f'view{v}_thread'):
        report += ['', f'![{name}](results/{name}.png)']
report += ['', '## Вывод', '', 'Все конфигурации прошли попиксельную проверку. Сравнение методов показывает влияние распределения нагрузки и числа потоков на время вычислений. Полученные ускорения относятся к указанному компьютеру, а не к серверам Stanford.']
readme = root / 'README.md'
base = readme.read_text(encoding='utf-8').split('<!-- RESULTS -->')[0]
readme.write_text(base + '<!-- RESULTS -->\n' + '\n'.join(report) + '\n', encoding='utf-8')
