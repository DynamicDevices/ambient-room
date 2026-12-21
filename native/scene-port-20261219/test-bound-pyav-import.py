# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Mandatory CI only. No media, credentials, networking or source observation.
import hashlib
import importlib.util
import os
from pathlib import Path
import sys
import sysconfig
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('bound_media_test',Path(__file__).with_name('local-media-peer.py'))
peer=importlib.util.module_from_spec(spec);spec.loader.exec_module(peer)


def config(site):
    paths=list((site/'av').rglob('*'))
    if (site/'av.libs').exists():paths.extend((site/'av.libs').rglob('*'))
    return {'pyav_site':str(site),'sources':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}}


class BoundPyAVTests(unittest.TestCase):
    def setUp(self):self.finders=list(sys.meta_path)
    def tearDown(self):
        sys.meta_path[:]=self.finders
        for name in list(sys.modules):
            if name=='av' or name.startswith('av.'):del sys.modules[name]

    def test_only_bound_source_loads_without_site_or_bytecode_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            site=Path(directory);package=site/'av';package.mkdir()
            (package/'__init__.py').write_text('from .bound import VALUE\n')
            (package/'bound.py').write_text('VALUE=17\n')
            binding=config(site);peer.install_pyav_imports(binding)
            (package/'unbound.py').write_text('raise RuntimeError("must not execute")\n')
            (site/'unlisted_external.py').write_text('raise RuntimeError("must not execute")\n')
            import av
            self.assertEqual(av.VALUE,17);self.assertEqual(av.__file__,str(package/'__init__.py'))
            self.assertNotIn(str(site),sys.path)
            self.assertIsNone(importlib.util.find_spec('unlisted_external'))
            with self.assertRaisesRegex(ModuleNotFoundError,'Unbound PyAV module'):
                __import__('av.unbound')

    def test_source_drift_refuses_before_module_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            site=Path(directory);package=site/'av';package.mkdir()
            path=package/'__init__.py';path.write_text('VALUE=1\n')
            binding=config(site);peer.install_pyav_imports(binding)
            path.write_text('raise RuntimeError("must not execute")\n')
            with self.assertRaisesRegex(AssertionError,'PyAV import drift'):__import__('av')

    def test_z_real_installed_pyav_native_extensions_import_in_no_site_mode(self):
        self.assertTrue(sys.flags.isolated and sys.flags.no_site and sys.flags.ignore_environment and sys.dont_write_bytecode)
        site=Path(sysconfig.get_paths()['purelib'])
        self.assertNotIn(str(site),sys.path)
        peer.install_pyav_imports(config(site))
        import av
        self.assertTrue(callable(av.open));self.assertTrue(av.library_versions)
        self.assertTrue(any(name.startswith('av.') and str(getattr(module,'__file__','')).endswith(tuple(importlib.machinery.EXTENSION_SUFFIXES)) for name,module in sys.modules.items()))
        self.assertNotIn(str(site),sys.path);self.assertNotIn('site',sys.modules)


if __name__=='__main__':unittest.main()
