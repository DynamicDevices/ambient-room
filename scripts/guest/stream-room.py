#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by https://cheerlights.com/live/
"""Paced H.264/AAC copy loop; no stream key in argv or diagnostic output."""
import argparse
import datetime
from fractions import Fraction
import os
from pathlib import Path
import re
import signal
import threading
import time

import av

HALT = threading.Event()


def layout(media):
    with av.open(str(media)) as source:
        streams = [s for s in source.streams if s.type in ("audio", "video")]
        if sorted(s.codec_context.name for s in streams) != ["aac", "h264"]:
            raise ValueError("unsupported media")
        starts, ends = [], []
        for packet in source.demux(streams):
            if packet.dts is None or packet.pts is None or not packet.size:
                continue
            starts.append(packet.dts * packet.time_base)
            ends.append(max(packet.dts, packet.pts) * packet.time_base
                        + (packet.duration or 0) * packet.time_base)
        if not starts or max(ends) <= min(starts):
            raise ValueError("empty media")
        return min(starts), max(ends) - min(starts)


def copy_loop(media, target, deadline, *, network=False, loops=None, paced=True,
              ca_file="/etc/ssl/certs/ca-certificates.crt"):
    begin, span = layout(media)
    options = ({"tls_verify": "1", "ca_file": ca_file,
                "rw_timeout": "10000000"} if network else {})
    started = time.monotonic()
    count = 0
    output = av.open(str(target), mode="w", format="flv", options=options,
                     timeout=(10.0, 10.0) if network else None)
    try:
        with av.open(str(media)) as source:
            mapping = {s.index: output.add_stream(template=s) for s in source.streams
                       if s.type in ("audio", "video")}
        while not HALT.is_set() and time.time() < deadline:
            if loops is not None and count >= loops:
                break
            with av.open(str(media)) as source:
                for packet in source.demux():
                    if packet.stream.index not in mapping or packet.dts is None or not packet.size:
                        continue
                    if packet.pts is None:
                        continue
                    base = packet.time_base
                    shift = span * count - begin
                    packet.dts += round(shift / base)
                    packet.pts += round(shift / base)
                    if paced:
                        delay = started + float(packet.dts * base) - time.monotonic()
                        if delay > 0:
                            HALT.wait(min(delay, max(0, deadline - time.time())))
                    if HALT.is_set() or time.time() >= deadline:
                        return count
                    packet.stream = mapping[packet.stream.index]
                    output.mux(packet)
            count += 1
        return count
    finally:
        output.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--test-output", type=Path)
    parser.add_argument("--test-loops", type=int, default=2)
    args = parser.parse_args()
    # libav errors may include a URL. Never allow its diagnostics to disclose a key.
    av.logging.set_level(-8)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: HALT.set())
    if args.test_output is not None:
        if not 1 <= args.test_loops <= 3 or args.test_output.exists():
            raise ValueError("invalid test destination")
        count = copy_loop(args.media, args.test_output, time.time() + 60,
                          loops=args.test_loops, paced=False)
        print("offline-remux-ok loops=" + str(count), flush=True)
        return
    expiry = datetime.datetime.fromisoformat(os.environ["STOP_AT"].replace("Z", "+00:00"))
    if expiry.tzinfo is None or expiry.timestamp() <= time.time():
        raise ValueError("invalid deadline")
    key = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "stream-key").read_text().strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,256}", key):
        raise ValueError("invalid credential")
    target = "rtmps://a.rtmps.youtube.com:443/live2/" + key
    # Native libraries can write directly to stderr; it must not become a key log.
    with open(os.devnull, "w") as sink:
        os.dup2(sink.fileno(), 2)
    print("encoder-starting", flush=True)
    copy_loop(args.media, target, expiry.timestamp(), network=True)
    print("encoder-stopped", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Deliberately omit exception text, URLs, credential values and traceback.
        print("encoder-failed (details withheld to protect credentials)", flush=True)
        raise SystemExit(1)
