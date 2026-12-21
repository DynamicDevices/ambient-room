# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
"""Check actual later hosted-CI interpreter settings, not just exported text."""
import os
import sys
import unittest


class HostedPythonEnvironmentTests(unittest.TestCase):
    def test_hosted_python_cache_isolation(self):
        if os.environ.get('GITHUB_ACTIONS')=='true':
            self.assertTrue(sys.dont_write_bytecode)
            self.assertEqual(sys.pycache_prefix,'/proc/ambient-room-no-bytecode')


if __name__=='__main__':unittest.main()
