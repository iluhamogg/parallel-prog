import csv
import re
import subprocess
import sys
from pathlib import Path

sizes = [200, 400, 800, 1200, 1600, 2000]
processes = [1, 2, 4, 8, 16]
root = Path('results')
root.mkdir(exist_ok=True)
with (root / 'raw.csv').open('w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['N', 'processes', 'repeat', 'time_sec'])
    for n in sizes:
        folder = root / str(n)
        folder.mkdir(exist_ok=True)
        subprocess.run([sys.executable, str(Path('generate.py').resolve()), str(n)], cwd=str(folder), check=True)
        for p in processes:
            for repeat in range(1, 4):
                output = folder / ('result_{}_{}.txt'.format(p, repeat))
                cmd = ['mpirun', '-np', str(p), './matrix_mpi', str(folder/'A.txt'), str(folder/'B.txt'), str(output)]
                r = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, universal_newlines=True, timeout=600)
                print(r.stdout, end='', flush=True)
                m = re.search(r'N=(\d+) processes=(\d+) time_sec=([0-9.]+)', r.stdout)
                if not m or int(m.group(1)) != n or int(m.group(2)) != p or float(m.group(3)) <= 0:
                    raise RuntimeError('Invalid MPI measurement')
                writer.writerow([n, p, repeat, m.group(3)])
                f.flush()
print('Completed: 90 measurements', flush=True)
