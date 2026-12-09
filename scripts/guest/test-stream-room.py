#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
"""Finite offline tests: decode timeline, pacing, deadline and TLS rejection."""
import importlib.util
from pathlib import Path
import socket
import ssl
import subprocess
import tempfile
import time

import av

spec = importlib.util.spec_from_file_location("stream_room", Path(__file__).with_name("stream-room.py"))
room = importlib.util.module_from_spec(spec)
spec.loader.exec_module(room)
av.logging.set_level(-8)
media = Path(__file__).parents[2] / "artifacts/ambient-360-trial.mp4"

with tempfile.TemporaryDirectory(prefix="ambient-stream-test-") as temp:
    root = Path(temp)
    result = root / "two-loops.flv"
    assert room.copy_loop(media, result, time.time() + 30, loops=2, paced=False) == 2
    last, counts = {}, {}
    with av.open(str(result)) as source:
        assert sorted(s.codec_context.name for s in source.streams) == ["aac", "h264"]
        assert 24 <= source.duration / av.time_base < 25
        for packet in source.demux():
            if packet.dts is None:
                continue
            previous = last.get(packet.stream.index)
            assert previous is None or packet.dts > previous
            last[packet.stream.index] = packet.dts
            counts[packet.stream.type] = counts.get(packet.stream.type, 0) + 1
    assert counts["video"] == 480 and counts["audio"] > 1000
    print("two-loop-timeline-ok", flush=True)
    started = time.monotonic()
    room.copy_loop(media, root / "paced.flv", time.time() + 1.5)
    assert 1.3 <= time.monotonic() - started <= 3
    print("pacing-and-deadline-ok", flush=True)
    cert, key = root / "cert.pem", root / "key.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-days", "1", "-subj", "/CN=localhost", "-keyout", str(key),
                    "-out", str(cert)], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    # Use a separate TLS process: a Python TLS thread can deadlock against a
    # native libav call holding the GIL. Bound the probe with an OS subprocess.
    import select
    for trust_fixture in (False, True):
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1", 0))
            port = reserve.getsockname()[1]
        with (root / "tls.log").open("w+") as errors:
            server = subprocess.Popen(["openssl", "s_server", "-accept", "127.0.0.1:" + str(port),
                                       "-cert", str(cert), "-key", str(key), "-naccept", "1"],
                                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=errors)
            try:
                assert select.select([server.stdout], [], [], 5)[0]
                # Read only startup lines, not a spin/retry loop.
                banner = server.stdout.readline()
                if b"ACCEPT" not in banner:
                    assert select.select([server.stdout], [], [], 5)[0]
                    assert b"ACCEPT" in server.stdout.readline()
                url = "rtmps://127.0.0.1:" + str(port) + "/live2/synthetic-only"
                ca = str(cert) if trust_fixture else "/etc/ssl/certs/ca-certificates.crt"
                probe = subprocess.run(["/usr/bin/python3", "-c",
                    "import av,sys,time,importlib.util; av.logging.set_level(-8); "
                    "s=importlib.util.spec_from_file_location('r',sys.argv[1]); "
                    "r=importlib.util.module_from_spec(s); s.loader.exec_module(r); "
                    "r.copy_loop(sys.argv[2],sys.argv[3],time.time()+10,network=True,"
                    "loops=1,ca_file=sys.argv[4])", str(Path(__file__).with_name("stream-room.py")),
                    str(media), url, ca],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
                assert probe.returncode != 0
            finally:
                server.terminate()
                server.wait(timeout=5)
        print("hostname-mismatch-rejected" if trust_fixture else "untrusted-tls-rejected", flush=True)
