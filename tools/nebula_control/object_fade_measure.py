"""Measure the additional unobstructed nebula pass without launching the game."""
import sys
import object_fade as trial
import badlands_quality as volume

if __name__=='__main__':
    trial.task.probe.hidden.run_hidden('measure',__file__)
    volume.OUT=trial.OUT/'timing'
    volume.task.OUT=volume.OUT
    volume.measure()
