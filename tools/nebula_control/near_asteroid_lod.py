"""Check/build/install the fixed level2 mesh and shared buffer for near decorations."""
import band_lod2 as job

job.configure(job.ROOT / 'out/graphics_settings/nebula_asteroid_mesh/lod/decor/near_fixed')
job.band.SOURCES += ('tools/nebula_control/near_asteroid_lod.py',)

if __name__ == '__main__':
    job.main(__file__)
