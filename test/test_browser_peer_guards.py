# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import importlib.util
import os
from pathlib import Path
import signal
import stat
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

GUEST=Path(__file__).resolve().parents[1]/'scripts/guest'
sys.path.insert(0,str(GUEST))
from browser_room_transport import DeadlineFIFO, read_packet, write_packet
spec=importlib.util.spec_from_file_location('browser_peer',GUEST/'browser-room-peer.py')
peer=importlib.util.module_from_spec(spec);spec.loader.exec_module(peer)


class PeerGuards(unittest.TestCase):
    def test_stage_requires_exact_root_owned_0711_directory(self):
        stage=Mock();stage.parent=Path('/var/lib/ambient-room/diagnostics')
        stage.lstat.return_value=SimpleNamespace(st_uid=0,st_mode=stat.S_IFDIR|0o711)
        peer.validate_stage(stage)
        for mode,uid in [(0o755,0),(0o750,0),(0o777,0),(0o711,1000),(0o700,0)]:
            stage.lstat.return_value=SimpleNamespace(st_uid=uid,st_mode=stat.S_IFDIR|mode)
            with self.assertRaises(PermissionError):peer.validate_stage(stage)
            with self.assertRaises(PermissionError):peer.load_frozen_modules(stage)
        stage.lstat.return_value=SimpleNamespace(st_uid=0,st_mode=stat.S_IFLNK|0o711)
        with self.assertRaises(PermissionError):peer.validate_stage(stage)

    def test_reconnect_needs_a_new_cleared_disconnect_then_connect_then_snapshot(self):
        proof=peer.ReconnectProof()
        proof.note('connect');proof.note('disconnect',True);proof.note('connect')
        baseline=proof.baseline()
        self.assertFalse(proof.recovered(baseline,True))  # Startup retries are not proof.
        proof.note('connect');self.assertFalse(proof.recovered(baseline,True))
        proof.note('disconnect',True);self.assertFalse(proof.recovered(baseline,True))
        proof.note('connect');self.assertFalse(proof.recovered(baseline,False))
        self.assertTrue(proof.recovered(baseline,True))
        baseline=proof.baseline();proof.note('disconnect',False);proof.note('connect')
        self.assertFalse(proof.recovered(baseline,True))

    def budget(self):
        return peer.PeerDeadline(time.time()+60,seconds=.06)

    def test_fifo_open_read_and_backpressured_write_expire_and_close(self):
        for phase in ['open','read','partial','write']:
            with self.subTest(phase=phase),tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'pipe';os.mkfifo(path)
                anchor=None;io=None;budget=self.budget()
                try:
                    with self.assertRaises(TimeoutError):
                        if phase=='open':io=DeadlineFIFO(path,'w',budget.remaining)
                        else:
                            anchor=os.open(path,os.O_RDWR|os.O_NONBLOCK)
                            io=DeadlineFIFO(path,'w' if phase=='write' else 'r',budget.remaining)
                            if phase=='write':
                                while True:write_packet(io,{'test':True},b'x'*65536)
                            else:
                                if phase=='partial':os.write(anchor,b'\0\0')
                                read_packet(io)
                finally:
                    if io is not None:io.close();self.assertIsNone(io.fd)
                    if anchor is not None:os.close(anchor)

    def test_watchdog_interrupts_blocking_io_and_restores_alarm(self):
        before=signal.getsignal(signal.SIGALRM);budget=self.budget();r,w=os.pipe()
        try:
            budget.arm()
            with self.assertRaises(TimeoutError):os.read(r,1)
        finally:
            os.close(r);os.close(w);budget.close()
        self.assertEqual(signal.getsignal(signal.SIGALRM),before)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL),(0.0,0.0))

    def test_wall_expiry_is_checked_even_before_native_stage_limit(self):
        budget=peer.PeerDeadline(time.time()+2.03)
        time.sleep(.04)
        with self.assertRaises(TimeoutError):budget.remaining()


if __name__=='__main__':unittest.main()
