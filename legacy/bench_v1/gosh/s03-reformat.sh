#!/bin/sh
#====================
# Reformats and subsets the model outputs from the default format (binary or NetCDF)
# to NetCDF format files containing timeseries of selected stations
# corresponding to available observations (e.g. GRDC)
# This script can process one or multiple variables
# which can be passed as arguments
# For example:
# ./s03-reformat.sh dis
# OR
# ./s03-reformat.sh dis wse wsa
#====================


python run.py reformat $@
