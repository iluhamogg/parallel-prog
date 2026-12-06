import argparse
import csv
import platform
import re
import statistics
import subprocess
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

p = argparse.ArgumentParser()
p.add_argument("--sizes", nargs="+", type=int, default=[200,400,800,1200,1600,2000])
p.add_argument("--repeats", type=int, default=3)
a = p.parse_args()
if min(a.sizes) <= 0 or a.repeats <= 0:
    p.error("Positive sizes and repeats required")
blocks = [(8,8),(16,16),(32,8),(8,32),(32,32)]
root = Path(__file__).resolve().parent
out = root / "results"
out.mkdir(exist_ok=True)
exe = root / ("matrix_cuda.exe" if sys.platform == "win32" else "matrix_cuda")
def run(*args):
    return subprocess.check_output([str(x) for x in args], cwd=root, text=True)
rows = []
med = {}
with (out / "results.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["n","block_x","block_y","grid_x","grid_y","repeat","time_sec"])
    for n in a.sizes:
        print(run(sys.executable, "generate.py", n), end="", flush=True)
        for x,y in blocks:
            cmd = [exe,"A.txt","B.txt","result.txt",x,y]
            run(*cmd)  # warm-up
            times = []
            for r in range(1,a.repeats+1):
                log = run(*cmd)
                gpu = re.search(r"GPU=(.+)",log).group(1).strip()
                t = float(re.search(r"time_sec=([0-9.]+)",log).group(1))
                print(run(sys.executable,"check.py"),end="",flush=True)
                times.append(t)
                writer.writerow([n,x,y,(n+x-1)//x,(n+y-1)//y,r,t])
                f.flush()
            med[n,x,y] = statistics.median(times)
            print(n,x,y,med[n,x,y],flush=True)
with (out / "summary.csv").open("w",newline="",encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["n","block_x","block_y","median_sec"])
    for (n,x,y),t in med.items(): w.writerow([n,x,y,t])
for relative in (False,True):
    plt.figure(figsize=(9,5))
    for x,y in blocks:
        plt.plot(a.sizes,[med[n,16,16]/med[n,x,y] if relative else med[n,x,y] for n in a.sizes],marker="o",label=f"{x}x{y}")
    plt.xlabel("Matrix size N"); plt.ylabel("Relative speed (16x16 baseline)" if relative else "Time, s")
    plt.grid(alpha=.3); plt.legend(); plt.tight_layout()
    plt.savefig(out / ("relative_speed.png" if relative else "time_sec.png"),dpi=160); plt.close()
lines = ["## Результаты экспериментов", "", f"ОС: {platform.platform()}. GPU: {gpu}. Повторений: {a.repeats}. В таблице приведены медианы времени, с.", "", "| N | " + " | ".join(f"{x}×{y}" for x,y in blocks)+" |", "|---|"+"---:|"*len(blocks)]
for n in a.sizes:
    lines.append(f"| {n} | "+" | ".join(f"{med[n,x,y]:.9f}" for x,y in blocks)+" |")
lines += ["", "[Все отдельные замеры](results/results.csv) · [Медианы](results/summary.csv)", "", "![Время](results/time_sec.png)", "", "![Относительное ускорение](results/relative_speed.png)", "", "## Выводы", "", "Все измеренные результаты прошли проверку NumPy."]
for n in a.sizes:
    x,y=min(blocks,key=lambda b:med[n,*b]); lines.append(f"- N={n}: минимальная медиана у блока {x}×{y} ({med[n,x,y]:.9f} с), отношение времени блока 16×16 к этому времени — {med[n,16,16]/med[n,x,y]:.2f}.")
lines += ["", "Различия связаны с конфигурацией блоков, доступом к памяти и загрузкой GPU. Относительное ускорение рассчитано по отношению к блоку 16×16, а не к CPU."]
readme=root / "README.md"
base=readme.read_text(encoding="utf-8").split("<!-- RESULTS -->")[0]
readme.write_text(base+"<!-- RESULTS -->\n"+"\n".join(lines)+"\n",encoding="utf-8")
print("Completed. See README.md and results.")
