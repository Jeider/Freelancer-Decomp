"""Shared layer coordinates of the 1A sculpt and its Blender material."""
import numpy as np


def unit(x):
    return np.clip(x, 0., 1.)


def fault(x, y, z):
    return x - 115 + .13 * (z + 1170) + .18 * (y + 1510) + 32*np.sin(.008*z + .003*y)


def bedding(x, y, z):
    # Both the geometry and the material sample this elevation.
    shear = unit(.5 + fault(x, y, z) / 140)
    return z - .341*x - .062*y + 154*shear + 37*np.sin(.003*x + .002*y) + 24*np.sin(.004*y - .0025*z)
