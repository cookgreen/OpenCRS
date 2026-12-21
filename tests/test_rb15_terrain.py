import json, random, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as NS
import pygame
from game.world.map import IsometricMap
from game.world.shroud import feather_known,feather_visibility
from engine.rendering.frame_telemetry import FrameTelemetry

class TerrainParity(unittest.TestCase):
    def test_random_fog_cliffs_and_camera(self):
        rng=random.Random(15)
        m=IsometricMap(12,12,None,230,20)
        tiles={}
        art={}
        for i in range(4):
            base=pygame.Surface((60,30),pygame.SRCALPHA)
            pygame.draw.polygon(base,(25+i*40,150,190,255),[(30,0),(59,15),(30,29),(0,15)])
            extra=pygame.Surface((34,46),pygame.SRCALPHA)
            pygame.draw.polygon(extra,(200,80+i*30,70,190),[(0,0),(30,8),(22,45),(0,30)])
            art[i]=(base,extra if i%2 else None,(36,-8))
        # Include diagnostic missing art, mixed elevations and overlapping extensions.
        for x in range(12):
            for y in range(12):tiles[x,y]=NS(index=rng.randrange(5),subtile=0,height=rng.randrange(3))
        m.tiles=tiles;m.heights=(0,1,2);m.atlas=NS(images=lambda i,j:art.get(i))
        m._art_bounds=(-30,-23,60,40)
        cells=list(tiles)
        for soft in (False,True):
            m.soft_shroud=soft
            visible=set(rng.sample(cells,20));explored=visible|set(rng.sample(cells,60))
            fog=NS(visible=visible,explored=explored)
            for i in range(30):
                if i%7==0:m.offset_x+=.5;m.offset_y-=3
                if i%5==0:
                    c=rng.choice(cells);explored.symmetric_difference_update({c})
                c=rng.choice(cells);visible.symmetric_difference_update({c})
                size=(411,277) if i<15 else (351,213)
                actual=pygame.Surface(size);actual.fill((11,22,33))
                m.draw_terrain(actual,fog)
                expected=pygame.Surface(size);expected.fill((11,22,33))
                layer=pygame.Surface(size,pygame.SRCALPHA)
                lighting=pygame.Surface(size) if soft else None
                if soft:lighting.fill((72,72,72))
                m._draw_terrain(layer,fog,lighting)
                if soft:feather_visibility(layer,lighting);feather_known(layer)
                expected.blit(layer,(0,0))
                self.assertEqual(pygame.image.tobytes(actual,'RGBA'),pygame.image.tobytes(expected,'RGBA'),(soft,i))
        self.assertGreater(m.terrain_stats['lighting_only'],0)

class TelemetryTests(unittest.TestCase):
    def test_bounded_percentiles_and_export(self):
        t=FrameTelemetry(3)
        for n in range(5):t.record(draw=n,interval=n*2,invalid=float('nan'))
        report=t.report()
        self.assertEqual(report['samples'],3)
        self.assertEqual(report['phases']['draw'],dict(p50_ms=3,p95_ms=4,max_ms=4))
        self.assertNotIn('invalid',report['phases'])
        with tempfile.TemporaryDirectory() as tmp:
            p=t.export(Path(tmp)/'logs'/'performance.json',units=4)
            self.assertEqual(json.loads(p.read_text())['metadata'],{'units':4})
            self.assertFalse(p.with_suffix('.json.tmp').exists())

if __name__=='__main__':unittest.main()
