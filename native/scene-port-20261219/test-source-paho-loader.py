# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Mandatory CI only: imports existing Paho, never connects to a broker.
import importlib.util
import os
from pathlib import Path
import sys
import sysconfig
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('frozen_paho_test',Path(__file__).with_name('source-paho-loader.py'))
loader=importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)


class PahoTests(unittest.TestCase):
    def setUp(self):self.finders=list(sys.meta_path)
    def tearDown(self):
        sys.meta_path[:]=self.finders
        for name in list(sys.modules):
            if name=='paho' or name.startswith('paho.'):del sys.modules[name]

    def test_real_installed_paho_imports_without_site_or_bytecode(self):
        self.assertTrue(sys.flags.isolated and sys.flags.no_site and sys.flags.ignore_environment and sys.dont_write_bytecode)
        installed=Path(sysconfig.get_paths()['purelib'])/'paho'
        # CI's shared tool-cache permissions are not the production package
        # contract. Copy real installed SOURCE BYTES into a protected fixture;
        # never chmod the installed package or relax the production loader.
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'paho';root.mkdir(mode=0o700)
            for source in installed.rglob('*.py'):
                target=root/source.relative_to(installed)
                target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                raw=source.read_bytes();target.write_bytes(raw);target.chmod(0o600)
                self.assertEqual(target.read_bytes(),raw)
            manifest=loader.snapshot_paho(root,os.getuid())
            loader.install_paho(manifest,root,os.getuid())
            import paho.mqtt.client as mqtt
            self.assertTrue(callable(mqtt.Client));self.assertEqual(mqtt.__file__,str(root/'mqtt/client.py'))
            self.assertNotIn(str(root.parent),sys.path);self.assertNotIn('site',sys.modules)

    def test_writable_package_directory_is_still_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);package=root/'mqtt';package.mkdir(mode=0o700)
            (package/'client.py').write_text('value=1\n')
            manifest=loader.snapshot_paho(root,os.getuid())
            package.chmod(0o770)
            with self.assertRaisesRegex(ValueError,'unprotected Paho directory'):
                loader.install_paho(manifest,root,os.getuid())

    def test_changed_source_refuses_before_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'mqtt').mkdir();path=root/'mqtt/client.py';path.write_text('value=1\n')
            manifest=loader.snapshot_paho(root,os.getuid());path.write_text('raise RuntimeError("must not execute")\n')
            with self.assertRaisesRegex(ValueError,'source changed'):loader.install_paho(manifest,root,os.getuid())

    def test_import_never_falls_back_to_unbound_paho_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'mqtt').mkdir();(root/'mqtt/client.py').write_text('value=7\n')
            manifest=loader.snapshot_paho(root,os.getuid());loader.install_paho(manifest,root,os.getuid())
            import paho.mqtt.client as mqtt
            self.assertEqual(mqtt.value,7)
            (root/'mqtt/unbound.py').write_text('raise RuntimeError("unbound")\n')
            with self.assertRaisesRegex(ModuleNotFoundError,'Unbound Paho'):__import__('paho.mqtt.unbound')


if __name__=='__main__':unittest.main()
