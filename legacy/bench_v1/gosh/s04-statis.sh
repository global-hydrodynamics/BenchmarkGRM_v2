#!/bin/sh
#====================
#====================
# Calculates the model evaulation statistics for each model output
# This script can process one or multiple variables as shown below.
# For example:
# ./s04-statis.sh dis
# OR
# ./s04-statis.sh dis wse wsa
#====================

python run.py statis $@
