# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Both real exporters must reject unsafe inputs before browser capture."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class MonitorExportSourceIOTests(unittest.TestCase):
    def test_fifo_and_oversized_prepared_inputs_fail_without_capture(self):
        sha=lambda raw:hashlib.sha256(raw).hexdigest()
        for exporter in ('export-room-monitor-contexts.mjs','export-room-monitor-light-response.mjs'):
            for name,limit in (('sampling.json',16384),('room3d.bundle.js',16*1024*1024),
                               ('room-player-display.js',1024*1024)):
                for kind in ('fifo','oversized'):
                    with self.subTest(exporter=exporter,name=name,kind=kind),tempfile.TemporaryDirectory() as temporary:
                        root=Path(temporary);prepared=root/'prepared';prepared.mkdir()
                        output=root/'output';output.mkdir()
                        rgba=bytes(640*360*4);png=b'synthetic PNG, not decoded'
                        for filename,data in (('room3d.bundle.js',b'scene'),('room-player-display.js',b'player'),
                                ('player-original.rgba8',rgba),('player-texture.png',png)):
                            (prepared/filename).write_bytes(data)
                        manifest=dict(kind='ambient-room-monitor-sampling-experiment',complete=True,
                            synthetic_fixture=True,artwork_origin='original-source-prepared-bytes',mip_mode='canonical',
                            scene_sha256=sha(b'scene'),player_source_sha256=sha(b'player'),values=[],
                            records=[dict(kind='player',original_rgba_file='player-original.rgba8',
                                original_rgba_sha256=sha(rgba),texture_sha256=sha(png))])
                        (prepared/'sampling.json').write_text(json.dumps(manifest))
                        target=prepared/name;target.unlink()
                        if kind=='fifo':os.mkfifo(target)
                        else:
                            with target.open('wb') as stream:stream.truncate(limit+1)
                        result=subprocess.run(['node',str(Path(__file__).with_name(exporter)),str(prepared),str(output)],
                            capture_output=True,text=True,timeout=5)
                        self.assertNotEqual(result.returncode,0)
                        self.assertIn('Bounded regular file required',result.stderr)
                        self.assertEqual(list(output.iterdir()),[])


if __name__=='__main__':unittest.main()
