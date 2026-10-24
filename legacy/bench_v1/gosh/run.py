#!/usr/bin/env python
# coding=utf-8

###################
# 
# This program runs the whole program
#
###################

import sys
import main_code

flag = sys.argv[1:]

#print('flag =',flag)

try:
    main_code.main_act_driver(flag)
except Exception as e:
    print (e)

