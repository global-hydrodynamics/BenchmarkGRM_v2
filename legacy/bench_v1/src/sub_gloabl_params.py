#!/usr/bin/env python
# coding=utf-8
import os, re

def read_map_params(filename):
    with open(filename, "r") as file:
        lines = file.readlines()

    numbers = []
    for line in lines:
        # Remove leading and trailing whitespaces
        line = line.strip()

        # Skip lines that start with '!!' (comments)
        if line.startswith("!!"):
            continue

        # Extract the number from each line
        number = line.split("!!")[0].split(' ')[0].strip()
        numbers.append(float(number))

    [nlon, nlat, nlayer, csize, west, east, south, north] = numbers[:]

    return csize, west, east, south, north

def read_map_dir(filename):
    with open(filename, "r") as file:
        lines = file.readlines()

    for line in lines:
        match = re.search(r'CDIMINFO\s*=\s*"(.*)"', line)
        if match:
            directory = os.path.dirname(match.group(1))
            break

    return directory

# 
