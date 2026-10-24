#!/bin/sh
#====================
# Plots the overall summary of the model output evaluation
# and its comparison with other model outputs
# For example:
# ./s06-summary.sh dis
# OR
# ./s06-summary.sh dis wse wsa
#====================

python run.py summary $@
