#!/bin/sh
#====================
#Runs all of the functions available in main_code.py
#1. Initialization
#2. Pre-Visualization
#3. Reformatting [Discharge, WSE, WSA]
#4. Calculate statistics [Discharge, WSE, WSA]
#5. Detailed Visualization [Discharge, WSE, WSA]
#6. Summary [Discharge, WSE, WSA] 
#====================

python run.py default $@
