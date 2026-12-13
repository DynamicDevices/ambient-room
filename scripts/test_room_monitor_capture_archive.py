# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('monitor_capture_archive',Path(__file__).with_name('room-monitor-capture-archive.py'))
archive=importlib.util.module_from_spec(spec);spec.loader.exec_module(archive)


@unittest.skipUnless(Path('/usr/bin/zstd').is_file(),'installed zstd required')
class CaptureArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
        self.parent=Path(self.temporary.name);self.base=self.parent/'baseline';self.target=self.parent/'target'
        self.originals={}
        for root,change in ((self.base,b'baseline'),(self.target,b'changed!')):
            root.mkdir()
            source=b'original synthetic scene';player=b'original synthetic player'
            (root/'room3d.bundle.js').write_bytes(source);(root/'room-player-display.js').write_bytes(player)
            pixels=b'room pixels'*300+change
            (root/'pixels.bin').write_bytes(pixels)
            header=dict(kind='ambient-room-monitor-light-response-capture',complete=True,synthetic_fixture=True,
                scene_sha256=archive._sha(source),player_source_sha256=archive._sha(player),graphics={'renderer':'synthetic'},
                rows=[dict(sample=dict(file='pixels.bin',bytes=len(pixels),sha256=archive._sha(pixels)))])
            (root/'capture.json').write_text(json.dumps(header))
            self.originals[root]={p.name:p.read_bytes() for p in root.iterdir()}

    def pack(self):
        self.bundle=Path(archive.archive(self.target,self.base,self.parent)['directory'])
        return self.bundle

    def alter(self,callback):
        path=self.bundle/'archive.json';manifest=json.loads(path.read_bytes());callback(manifest)
        path.write_text(json.dumps(manifest))

    def test_roundtrip_every_byte_without_changing_originals(self):
        result=archive.archive(self.target,self.base,self.parent);self.bundle=Path(result['directory'])
        restored=Path(archive.restore(self.bundle,self.base,self.parent)['directory'])
        self.assertFalse(result['numerical_qualification'])
        self.assertEqual({p.name:p.read_bytes() for p in restored.iterdir()},self.originals[self.target])
        for root,before in self.originals.items():
            self.assertEqual({p.name:p.read_bytes() for p in root.iterdir()},before)

    def projection_fixture(self):
        import numpy as np
        for root in (self.base,self.target):
            header=json.loads((root/'capture.json').read_bytes())
            weights=np.full((48,74,4),.25,dtype='<f4');weights[:,:,3]=1
            original=weights.tobytes();weights[:,:,3]=.25;corrected=weights.tobytes()
            def asset(name,raw):
                (root/name).write_bytes(raw)
                return dict(file=name,bytes=len(raw),sha256=archive._sha(raw))
            record=asset('projection-original.weights32',original)
            header['projection']=asset('projection.weights32',corrected)
            header.update(capture_sha256='a'*64,seconds=0)
            origin=dict(method='bilinear-partition-of-unity-fourth-weight',original=record,
                corrected_sha256=archive._sha(corrected),scene_sha256=header['scene_sha256'],
                capture_sha256=header['capture_sha256'],seconds=0)
            header['projection_origin']=asset('projection-origin.json',json.dumps(origin).encode())
            (root/'capture.json').write_text(json.dumps(header))
            self.originals[root]={p.name:p.read_bytes() for p in root.iterdir()}

    def test_projection_roundtrip_passes_real_derivation_checker(self):
        self.projection_fixture();self.pack()
        restored=Path(archive.restore(self.bundle,self.base,self.parent)['directory'])
        spec=importlib.util.spec_from_file_location('response_checker',Path(__file__).with_name('check-room-monitor-light-response.py'))
        checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
        self.assertEqual(checker.projection_derivation(restored,json.loads((restored/'capture.json').read_bytes())),
            (self.target/'projection.weights32').read_bytes())
        self.assertEqual({p.name:p.read_bytes() for p in restored.iterdir()},self.originals[self.target])
        for root,before in self.originals.items():
            self.assertEqual({p.name:p.read_bytes() for p in root.iterdir()},before)

    def test_projection_sidecar_and_nested_asset_are_required(self):
        self.projection_fixture();self.pack()
        path=self.bundle/'projection-origin.json';raw=path.read_bytes()
        path.write_bytes(b'!'+raw[1:])
        with self.assertRaisesRegex(ValueError,'asset changed'):
            archive.restore(self.bundle,self.base,self.parent)
        path.write_bytes(raw)
        self.alter(lambda m:m['files'].__setitem__(slice(None),
            [row for row in m['files'] if row['target']['file']!='projection-original.weights32']))
        with self.assertRaisesRegex(ValueError,'complete archive layout'):
            archive.restore(self.bundle,self.base,self.parent)

    def test_invalid_nested_projection_descriptors_refuse_archive_and_restore(self):
        self.projection_fixture()
        valid=json.loads((self.target/'projection-origin.json').read_bytes())['original']
        for value in ('missing',None,{},[],{**valid,'file':'wrong.weights32'},
                      {**valid,'bytes':True},{**valid,'bytes':1},
                      {**valid,'sha256':'invalid'},{**valid,'sha256':'f'*64}):
            for operation in ('archive','restore'):
                with self.subTest(value=value,operation=operation):
                    for name,raw in self.originals[self.target].items():
                        (self.target/name).write_bytes(raw)
                    root=self.pack() if operation=='restore' else self.target
                    path=root/'projection-origin.json';origin=json.loads(path.read_bytes())
                    if value=='missing':origin.pop('original')
                    else:origin['original']=value
                    raw=json.dumps(origin).encode();path.write_bytes(raw)
                    path=root/'capture.json';header=json.loads(path.read_bytes())
                    header['projection_origin'].update(bytes=len(raw),sha256=archive._sha(raw))
                    path.write_text(json.dumps(header))
                    if operation=='restore':
                        self.alter(lambda m:m.update(capture_sha256=archive._sha(path.read_bytes())))
                    with self.assertRaises(ValueError):
                        (archive.archive if operation=='archive' else archive.restore)(root,self.base,self.parent)

    def test_changed_baseline_header_refused(self):
        self.pack();(self.base/'capture.json').write_bytes((self.base/'capture.json').read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'header changed'):archive.restore(self.bundle,self.base,self.parent)

    def test_changed_baseline_asset_refused(self):
        self.pack();(self.base/'pixels.bin').write_bytes(b'wrong seed')
        with self.assertRaisesRegex(ValueError,'asset changed'):archive.restore(self.bundle,self.base,self.parent)

    def test_corrupt_patch_refused(self):
        self.pack();(self.bundle/'0.zst').write_bytes(b'not a patch')
        with self.assertRaisesRegex(ValueError,'asset changed'):archive.restore(self.bundle,self.base,self.parent)

    def test_rehashed_malformed_patch_refused(self):
        self.pack();bad=b'not a zstd patch';(self.bundle/'0.zst').write_bytes(bad)
        self.alter(lambda m:m['files'][0].update(patch=dict(file='0.zst',bytes=len(bad),sha256=archive._sha(bad))))
        with self.assertRaisesRegex(ValueError,'codec failed'):archive.restore(self.bundle,self.base,self.parent)

    def test_symlink_patch_refused(self):
        self.pack();path=self.bundle/'0.zst';path.rename(self.bundle/'saved.zst');path.symlink_to('saved.zst')
        with self.assertRaises((OSError,ValueError)):archive.restore(self.bundle,self.base,self.parent)

    def test_missing_and_duplicate_assets_refused(self):
        self.pack();path=self.bundle/'archive.json';raw=path.read_bytes()
        self.alter(lambda m:m['files'].pop())
        with self.assertRaisesRegex(ValueError,'complete archive layout'):archive.restore(self.bundle,self.base,self.parent)
        path.write_bytes(raw);self.alter(lambda m:m['files'].__setitem__(1,m['files'][0]))
        with self.assertRaisesRegex(ValueError,'asset layout'):archive.restore(self.bundle,self.base,self.parent)

    def test_source_path_traversal_refused(self):
        raw=json.loads((self.target/'capture.json').read_bytes());raw['rows'][0]['sample']['file']='../outside'
        (self.target/'capture.json').write_text(json.dumps(raw))
        with self.assertRaisesRegex(ValueError,'plain local filename'):archive.archive(self.target,self.base,self.parent)

    def test_decoder_output_is_bounded(self):
        encoded=archive.codec(b'a'*20000,b'',limit=21000)
        with self.assertRaisesRegex(ValueError,'exceeds bound'):
            archive.codec(encoded,b'',decode=True,limit=20)

    def test_rehashed_wrong_graphics_context_refused(self):
        self.pack();path=self.bundle/'capture.json';header=json.loads(path.read_bytes())
        header['graphics']={'renderer':'different synthetic backend'}
        raw=json.dumps(header).encode();path.write_bytes(raw)
        self.alter(lambda m:m.update(capture_sha256=archive._sha(raw)))
        with self.assertRaisesRegex(ValueError,'matching source and graphics'):
            archive.restore(self.bundle,self.base,self.parent)


if __name__=='__main__':unittest.main()
