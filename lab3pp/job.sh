#!/bin/bash
#SBATCH --job-name=matrix_mpi
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=16
#SBATCH --cpus-per-task=1
#SBATCH --hint=nomultithread
#SBATCH --time=02:00:00
#SBATCH --mem=4G
#SBATCH --output=slurm-%j.out
set -eo pipefail
module purge
module load intel/mpi5
export OMP_NUM_THREADS=1
export I_MPI_PIN=1
export I_MPI_PIN_DOMAIN=core
export I_MPI_HYDRA_BOOTSTRAP=slurm
mkdir -p results
{ hostname; lscpu; mpirun --version; g++ --version; echo "SLURM_JOB_ID=$SLURM_JOB_ID"; } > results/environment.txt 2>&1
python3 cluster_experiment.py
tar -czf cluster_results.tar.gz results
echo 'Completed. Download cluster_results.tar.gz'
