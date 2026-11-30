"""Reuse assembly checks and verify the new descending cross sections."""
import bw_freighter_bf28_forebody_04 as build
import bw_freighter_bf28_forebody_03_check as checks

if __name__=='__main__':
    checks.build=build
    checks.main()
