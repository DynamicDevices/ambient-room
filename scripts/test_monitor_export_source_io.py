# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Both real exporters must reject unsafe inputs before browser capture."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class MonitorExportSourceIOTests(unittest.TestCase):
    def test_light_checker_refuses_fifo_and_oversized_sources(self):
        fields=('schema kind synthetic_fixture complete scene_sha256 capture_sha256 graphics seconds values '
            'source_owned_rgba player_source_sha256 uv lod projection projection_origin transfer rows artwork_scope '
            'continuous_cycle_qualified native_qualified live_acceptance credit recovered_partial_capture rechecked_shared_probes').split()
        for name,limit in (('room3d.bundle.js',16*1024*1024),('room-player-display.js',1024*1024)):
            for kind in ('fifo','oversized'):
                with self.subTest(name=name,kind=kind),tempfile.TemporaryDirectory() as temporary:
                    root=Path(temporary);source=b'synthetic source'
                    for filename in ('room3d.bundle.js','room-player-display.js'):
                        (root/filename).write_bytes(source)
                    manifest=dict.fromkeys(fields)
                    manifest.update(schema=1,kind='ambient-room-monitor-light-response-capture',synthetic_fixture=True,
                        complete=True,recovered_partial_capture=False,rechecked_shared_probes=False,seconds=0,
                        scene_sha256=hashlib.sha256(source).hexdigest(),
                        player_source_sha256=hashlib.sha256(source).hexdigest())
                    (root/'capture.json').write_text(json.dumps(manifest))
                    target=root/name;target.unlink()
                    if kind=='fifo':os.mkfifo(target)
                    else:
                        with target.open('wb') as stream:stream.truncate(limit+1)
                    result=subprocess.run([sys.executable,str(Path(__file__).with_name('check-room-monitor-light-response.py')),
                        str(root),'/nonexistent/native'],capture_output=True,text=True,timeout=5)
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn('regular asset exceeds payload allowance',result.stderr)

    def test_sampling_snapshot_fifos_fail_before_browser_or_output(self):
        # Both snapshot positions exercise the real CLI, including validation
        # of a regular primary snapshot before opening a FIFO held snapshot.
        snapshot=dict(tracks=[],index=None,elapsedSeconds=None,status='unavailable',
                      playing=False,levels=None,transitionTitle=None)
        for held in (False,True):
            with self.subTest(held=held),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary);output=root/'output';output.mkdir()
                primary=root/'snapshot.json';fifo=root/'pipe';os.mkfifo(fifo)
                primary.write_text(json.dumps(snapshot))
                inputs=[str(primary),str(output),str(fifo)] if held else [str(fifo),str(output)]
                result=subprocess.run(['node',str(Path(__file__).with_name('export-room-monitor-sampling.mjs')),*inputs],
                    capture_output=True,text=True,timeout=5)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('Bounded regular file required',result.stderr)
                self.assertNotIn('capture-ready',result.stdout)
                self.assertEqual(list(output.iterdir()),[])

    def test_sampling_checker_fifos_fail_before_reading(self):
        for name in ('sampling.json','black.rgba16'):
            with self.subTest(name=name),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary);scene=b'synthetic source, not executed'
                (root/'room3d.bundle.js').write_bytes(scene)
                manifest=dict(kind='ambient-room-monitor-sampling-experiment',complete=True,synthetic_fixture=True,
                    width=1024,height=1024,face=1,scene_sha256=hashlib.sha256(scene).hexdigest(),
                    records=[dict(kind='black',file='black.rgba16',sha256='0'*64)])
                (root/'sampling.json').write_text(json.dumps(manifest))
                target=root/name
                if target.exists():target.unlink()
                os.mkfifo(target)
                result=subprocess.run([sys.executable,str(Path(__file__).with_name('check-room-monitor-sampling.py')),str(root)],
                    capture_output=True,text=True,timeout=5)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('regular exact-size diagnostic file required',result.stderr)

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
