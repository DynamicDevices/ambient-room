// SPDX-License-Identifier: GPL-3.0-or-later
const video = document.querySelector('#video');
const status = document.querySelector('#status');
const loading = document.querySelector('#loading');
const feedback = document.querySelector('#feedback');
let hls;
function start() {
  hls?.destroy();
  loading.style.display = 'grid';
  loading.textContent = 'Warming up the workshop…';
  status.textContent = 'Connecting to the feed…';
  if (window.Hls?.isSupported()) {
    hls = new Hls({ liveSyncDurationCount: 2, liveMaxLatencyDurationCount: 5, maxBufferLength: 6 });
    hls.loadSource('/stream/live.m3u8'); hls.attachMedia(video);
    hls.on(Hls.Events.MANIFEST_PARSED, () => video.play().catch(() => {
      video.controls = true; loading.style.display = 'none'; status.textContent = 'Press play to watch';
    }));
    hls.on(Hls.Events.ERROR, (_, data) => {
      if (data.fatal) { status.textContent = 'Feed interrupted'; loading.style.display = 'grid'; loading.textContent = 'Feed stopped. Use “Reload video” below.'; }
    });
  } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
    video.src = '/stream/live.m3u8'; video.controls = true; video.play().catch(() => {});
  } else { status.textContent = 'Video unsupported'; loading.textContent = 'Use a browser supporting HLS or MediaSource.'; }
}
video.addEventListener('playing', () => { loading.style.display = 'none'; status.textContent = 'LIVE · FROM THIS COMPUTER'; document.querySelector('.feedbar').classList.add('playing'); });
video.addEventListener('waiting', () => { status.textContent = 'Buffering…'; document.querySelector('.feedbar').classList.remove('playing'); });
document.querySelector('#reload').addEventListener('click', start);
function showState(state) {
  for (const button of document.querySelectorAll('[data-color]')) button.setAttribute('aria-pressed', String(button.dataset.color === state.color));
  for (const button of document.querySelectorAll('[data-weather]')) button.setAttribute('aria-pressed', String(button.dataset.weather === state.weather));
}
async function command(payload, message) {
  try {
    const response = await fetch('/api/control', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    showState(result.state); feedback.textContent = message + ' Allow a few seconds for the live video to catch up.';
  } catch (error) { feedback.textContent = `Could not change the room: ${error.message}. Check that the local server is running.`; }
}
for (const button of document.querySelectorAll('[data-color]')) button.addEventListener('click', () => command({ color: button.dataset.color }, `The lights are now ${button.dataset.color}.`));
for (const button of document.querySelectorAll('[data-weather]')) button.addEventListener('click', () => command({ weather: button.dataset.weather }, `Weather changed to ${button.dataset.weather}.`));
document.querySelector('#wave').addEventListener('click', () => command({ wave: true }, 'The cat heard you.'));
async function refresh() {
  try {
    const response = await fetch('/api/state');
    if (!response.ok) throw new Error('Server unavailable');
    const state = await response.json(); showState(state);
    document.querySelector('#clock').textContent = `${String(Math.floor(state.seconds / 60)).padStart(2, '0')}:${String(Math.floor(state.seconds % 60)).padStart(2, '0')}`;
    document.querySelector('#metrics').textContent = `${state.format}. Measured source rate: ${state.fps.toFixed(1)} fps. Recent encoded video: ${state.kbps} kbps. Skipped render ticks: ${state.skipped}. No CPU estimate is displayed without measuring both processes.`;
    if (state.error) { status.textContent = 'Encoder stopped'; loading.style.display = 'grid'; loading.textContent = 'The encoder stopped. Check the server terminal.'; }
  } catch { status.textContent = 'Local server disconnected'; }
}
start(); refresh();
const timer = setInterval(refresh, 3000);
window.addEventListener('pagehide', () => { clearInterval(timer); hls?.destroy(); });
