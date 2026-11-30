"""Compatibility entry point for the current DATA-backed courier bar checks."""
import runpy
from check_bar import main

if __name__ == '__main__':
    runpy.run_module('check_bar', run_name='__main__')
