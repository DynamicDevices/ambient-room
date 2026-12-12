# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite private WebGL startup probe, not full-room or stream qualification."""
import html.parser
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile

ROOT = Path('/opt/ambient-room/renderer-trial-20261211-132543')
BROWSER = ROOT / 'payload/opt/brave.com/brave/brave'
PAGE = '''<!doctype html><meta charset="utf-8"><pre id="result"></pre><script>
const canvas=document.createElement('canvas');canvas.width=canvas.height=2;
const gl=canvas.getContext('webgl2');let result={webgl2:false};
if(gl){gl.clearColor(.25,.5,.75,1);gl.clear(gl.COLOR_BUFFER_BIT);
const pixel=new Uint8Array(4);gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
const debug=gl.getExtension('WEBGL_debug_renderer_info');
result={webgl2:true,pixel:[...pixel],renderer:String(gl.getParameter(
debug?debug.UNMASKED_RENDERER_WEBGL:gl.RENDERER))};}
document.querySelector('#result').textContent=JSON.stringify(result);
</script>'''


class Result(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.text = ''

    def handle_starttag(self, tag, attrs):
        if tag == 'pre' and ('id', 'result') in attrs:
            self.active = True

    def handle_endtag(self, tag):
        if tag == 'pre':
            self.active = False

    def handle_data(self, text):
        if self.active:
            self.text += text


def main():
    with tempfile.TemporaryDirectory(prefix='probe-', dir=ROOT / 'work') as name:
        directory = Path(name)
        page = directory / 'probe.html'
        page.write_text(PAGE)
        args = [str(BROWSER), '--headless=new', '--no-first-run', '--no-default-browser-check',
                '--disable-background-networking', '--disable-sync', '--disable-extensions',
                '--disable-component-update', '--disable-dev-shm-usage', '--renderer-process-limit=1',
                '--user-data-dir=' + str(directory / 'profile'), '--dump-dom', page.as_uri()]
        child = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True, cwd=directory, env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8',
                                                       'TMPDIR': str(directory)})
        try:
            stdout, stderr = child.communicate(timeout=90)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.communicate()
            return {'phase': 'browser-timeout', 'qualification': False}
        # Private fresh profile, no account, credentials or URLs supplied by a user.
        (ROOT / 'work/browser-stderr.log').write_bytes(stderr)
        (ROOT / 'work/browser-stdout.html').write_bytes(stdout)
        result = Result()
        result.feed(stdout.decode('utf-8', errors='replace'))
        try:
            value = json.loads(result.text)
        except (ValueError, TypeError):
            value = {'webgl2': False}
        good = (child.returncode == 0 and value.get('webgl2') is True
                and type(value.get('pixel')) is list and len(value['pixel']) == 4
                and all(abs(a - b) <= 1 for a, b in zip(value['pixel'], [64, 128, 191, 255])))
        return {'phase': 'webgl-startup', 'exit_code': child.returncode,
                'webgl': value, 'qualification': good, 'full_room_qualification': False,
                'stderr_tail': stderr[-1400:].decode('utf-8', errors='replace')}


if __name__ == '__main__':
    value = main()
    print(json.dumps(value))
    raise SystemExit(0 if value['qualification'] else 1)
