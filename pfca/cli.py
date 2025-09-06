#!/usr/bin/env python3
from pfca.render import PatternFormation

import argparse
import sys
import time

from PyQt5.QtGui import *

def main():
    app = QGuiApplication([])

    parser = argparse.ArgumentParser(description="Generate images with the Pattern Formation Automata.")

    parser.add_argument("-j1", type=float, default=1, 
            help="Activationstrength 1")
    parser.add_argument("-j2", type=float, default=-0.3, 
            help="Activationstrength 2")
    parser.add_argument("-r1", type=int, default=3, 
            help="Range of activation 1")
    parser.add_argument("-r2", type=int, default=6, 
            help="Range of activation 2")
    parser.add_argument("-bias", type=float, default=6, 
            help="Activationbias")
    parser.add_argument("-rate", type=float, default=0.1,
            help="Fraction of cells updated per step.")
    parser.add_argument("-N", type=int, default=1, 
            help="Number of processes used.")
    parser.add_argument("-steps", type=int, default=200, 
            help="Number of steps.")
    parser.add_argument(
            "-border", choices=["wrap", "-1", "0", "1"], default="wrap",
            help="Boundary condition.")
    parser.add_argument("target", type=str,
            help="Target file.")

    args = parser.parse_args()

    assert args.rate >= 0 and args.rate <= 1
    assert args.N > 0
    assert args.r1 <= args.r2
    assert args.r1 > 0
    assert args.r2 > 0

    bt = parser.border
    if bt == 'wrap':
        borderType = 'wrap'
        borderValue = 0
    elif bt == '-1':
        borderType = 'value'
        borderValue = -1
    elif bt == '0':
        borderType = 'value'
        borderValue = 0
    elif bt == '1':
        borderType = 'value'
        borderValue = 1
    else:
        assert False # should never be reached

    updateRate = args.rate
    params = PatternFormation.Parameters()
    params.j1 = args.j1
    params.j2 = args.j2
    params.r1 = args.r1
    params.r2 = args.r2
    params.h = args.bias
    seqR = PatternFormation(n=args.N)

    steps = args.steps
    start = time.time()
    for i in range(steps):
        end = time.time()
        if end - start >= 1:
            print("{}% done.".format(i / steps * 100))
            start = end
        seqR.step(params, updateRate, borderType, borderValue)
    seqR.stop()
    seqR.saveImage(args.f)

if __name__ == '__main__':
    main()
