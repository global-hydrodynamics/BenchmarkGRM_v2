#!/bin/sh

#*** PBS setting when needed
#PBS -N QSUB.Benchmarking
#PBS -j oe
#PBS -q E10
#PBS -l select=1:ncpus=1:mem=20gb
#PBS -m ea
#PBS -V

#================================================
cd $PBS_O_WORKDIR

python run.py reformat_wsa
