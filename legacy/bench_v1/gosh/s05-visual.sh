#!/bin/sh
#====================
#====================
# Visulizes the model ouputs against the observations
# This script can process one or multiple variables as shown below.
# For example:
# ./s05-visual.sh dis
# OR
# ./s05-visual.sh dis wse wsa
#====================

python run.py visual $@
