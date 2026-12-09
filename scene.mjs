// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
import { createCanvas } from '@napi-rs/canvas';

export const COLORS = { amber: '#ffb85b', coral: '#ff7b83', mint: '#85e3b4', violet: '#b59bff', blue: '#78bdff' };
export const initialState = () => ({ color: 'amber', weather: 'rain', waveAt: -100, changedAt: 0 });
export function updateState(state, command, seconds) {
  if (!command || typeof command !== 'object' || Array.isArray(command)) return false;
  const keys = Object.keys(command);
  if (keys.length !== 1) return false;
  if (keys[0] === 'color' && Object.hasOwn(COLORS, command.color)) state.color = command.color;
  else if (keys[0] === 'weather' && ['rain', 'clear', 'snow'].includes(command.weather)) state.weather = command.weather;
  else if (keys[0] === 'wave' && command.wave === true) state.waveAt = seconds;
  else return false;
  state.changedAt = seconds;
  return true;
}

export function makeScene() {
  const canvas = createCanvas(640, 360);
  const c = canvas.getContext('2d');
  c.imageSmoothingEnabled = false;
  const rect = (x, y, w, h, color) => { c.fillStyle = color; c.fillRect(Math.round(x), Math.round(y), w, h); };
  const text = (value, x, y, size, color) => { c.fillStyle = color; c.font = `${size}px monospace`; c.fillText(value, x, y); };
  function plant(x, y, scale = 1) {
    rect(x, y, 18 * scale, 16 * scale, '#b36d59'); rect(x - 2, y, 22 * scale, 4 * scale, '#db9675');
    rect(x + 8 * scale, y - 28 * scale, 3 * scale, 30 * scale, '#517a69');
    [[0,-23], [12,-32], [-7,-12], [13,-15]].forEach(([dx, dy]) => {
      rect(x + dx * scale, y + dy * scale, 13 * scale, 6 * scale, '#719a7c');
      rect(x + (dx + 2) * scale, y + (dy - 3) * scale, 8 * scale, 4 * scale, '#91b58b');
    });
  }
  return {
    canvas,
    draw(t, state) {
      const accent = COLORS[state.color];
      const evening = (Math.sin(t / 38) + 1) / 2;
      rect(0, 0, 640, 360, '#252637');
      rect(0, 0, 640, 281, '#343342');
      for (let x = 0; x < 640; x += 32) rect(x, 0, 1, 281, '#3b3847');
      rect(0, 274, 640, 10, '#211f2c'); rect(0, 284, 640, 76, '#55424b');
      for (let y = 290; y < 360; y += 18) {
        rect(0, y, 640, 1, '#3d3340');
        for (let x = (y % 36) * 4; x < 640; x += 108) rect(x, y, 1, 18, '#40333e');
      }
      // The window: hand-drawn layers, not a photograph or copied sprite.
      rect(52, 39, 222, 181, '#1c202e'); rect(58, 45, 210, 165, '#62545b');
      const sky = c.createLinearGradient(0, 48, 0, 206);
      sky.addColorStop(0, '#202d4b'); sky.addColorStop(1, evening > .5 ? '#a66f86' : '#655b81');
      c.fillStyle = sky; c.fillRect(64, 51, 198, 153);
      for (let i = 0; i < 22; i++) {
        const x = 68 + ((i * 43) % 187), y = 55 + ((i * 17) % 58);
        rect(x, y, 1 + (i % 3 === 0), 1, Math.sin(t + i) > -.3 ? '#d5c6b8' : '#76768e');
      }
      rect(221, 65, 16, 16, '#ebd6be'); rect(217, 61, 13, 16, '#2b3452');
      for (let i = 0; i < 9; i++) {
        const x = 64 + i * 24, h = 32 + ((i * 19) % 51);
        rect(x, 204 - h, 22, h, i % 2 ? '#373649' : '#30334a');
        for (let wy = 212 - h; wy < 194; wy += 14) for (let wx = x + 5; wx < x + 18; wx += 9) {
          rect(wx, wy, 4, 6, (i + wx + wy) % 4 === 0 ? accent : '#6f606c');
        }
      }
      c.save(); c.beginPath(); c.rect(64, 51, 198, 153); c.clip();
      if (state.weather !== 'clear') for (let i = 0; i < 90; i++) {
        const speed = state.weather === 'rain' ? 100 : 20;
        const y = 47 + ((i * 37 + t * speed) % 160);
        const x = 59 + ((i * 61 + Math.sin(t + i) * (state.weather === 'snow' ? 7 : 1)) % 210);
        rect(x, y, state.weather === 'rain' ? 1 : 2, state.weather === 'rain' ? 7 : 2, '#c3c6d9');
      }
      c.restore();
      rect(158, 47, 7, 159, '#62545b'); rect(60, 127, 205, 5, '#62545b');
      rect(49, 210, 229, 9, '#ac7d75'); rect(54, 219, 220, 5, '#694e59');
      // Books and small prints.
      rect(323, 63, 154, 7, '#ac7d75'); rect(328, 70, 5, 6, '#201f2b'); rect(464, 70, 5, 6, '#201f2b');
      ['#b77873','#929288','#c5a17b','#6f8f90','#ac7b87'].forEach((col, i) => {
        rect(335 + i * 13, 33 + i % 2 * 5, 10, 30 - i % 2 * 5, col);
        rect(337 + i * 13, 40 + i % 2 * 5, 6, 2, '#e1c4a0');
      });
      plant(436, 49, .6);
      rect(513, 61, 56, 70, '#9d786b'); rect(517, 65, 48, 62, '#d4b49b');
      rect(522, 70, 38, 43, '#33475b'); rect(527, 90, 8, 23, '#728a82'); rect(540, 78, 4, 35, '#a99d8b');
      text('STAY CURIOUS', 520, 121, 5, '#55424b');
      // Fairy-light wire, with a colour wave moving from left to right.
      c.strokeStyle = '#211e2c'; c.lineWidth = 2; c.beginPath(); c.moveTo(20, 15);
      for (let x = 20; x <= 620; x += 10) c.lineTo(x, 16 + Math.sin((x - 20) / 600 * Math.PI) * 21);
      c.stroke();
      for (let i = 0; i < 19; i++) {
        const x = 25 + i * 32, y = 17 + Math.sin((x - 20) / 600 * Math.PI) * 21;
        const active = t - state.changedAt > i * .065;
        c.save(); c.globalAlpha = .12 + .04 * Math.sin(t * 2 + i); c.fillStyle = active ? accent : '#ecdec3';
        c.fillRect(x - 9, y - 2, 22, 23); c.restore();
        rect(x, y, 2, 4, '#322c35'); rect(x - 1, y + 4, 5, 6, active ? accent : '#ecdec3');
      }
      // Workbench, little computer, lamp and radio.
      rect(293, 241, 302, 11, '#b98770'); rect(297, 252, 294, 6, '#6d4a47');
      rect(308, 258, 10, 68, '#42303c'); rect(572, 258, 10, 68, '#42303c');
      rect(348, 163, 104, 69, '#c1ab96'); rect(353, 168, 94, 57, '#3d3c4b');
      rect(359, 174, 82, 45, '#172b35');
      text('AFTER HOURS', 366, 186, 8, accent); text('small things,', 366, 199, 6, '#9db7ac');
      text('made slowly.', 366, 210, 6, '#9db7ac');
      rect(390, 232, 20, 7, '#9a887c'); rect(372, 238, 56, 3, '#c1ab96');
      rect(350, 243, 93, 4, '#e0bfa1');
      rect(474, 235, 29, 6, '#b6a08b'); rect(487, 190, 4, 46, '#c8aa89');
      rect(467, 182, 44, 9, accent); rect(473, 173, 32, 9, '#d9ac77');
      c.save(); c.globalAlpha = .08; c.fillStyle = accent; c.beginPath(); c.moveTo(469, 192); c.lineTo(513, 192); c.lineTo(545, 241); c.lineTo(439, 241); c.fill(); c.restore();
      rect(531, 214, 43, 26, '#805d53'); rect(535, 219, 23, 16, '#392f3d');
      for (let i = 0; i < 6; i++) rect(537 + i * 3, 222, 1, 10, '#a18172');
      rect(563, 220, 6, 6, '#d7b18b'); rect(563, 231, 6, 3, accent);
      // Cup with drifting steam.
      rect(320, 228, 15, 13, '#d5b29b'); rect(335, 231, 5, 7, '#d5b29b'); rect(336, 233, 2, 3, '#343342');
      for (let i = 0; i < 3; i++) {
        const rise = (t * 10 + i * 8) % 26;
        c.save(); c.globalAlpha = (1 - rise / 26) * .5;
        rect(325 + Math.sin(t * 2 + i) * 3, 226 - rise, 2, 4, '#ddd0c2'); c.restore();
      }
      plant(64, 284, 1.5);
      // Woven rug and an original sleeping orange cat.
      rect(184, 303, 271, 38, '#87656c'); rect(191, 308, 257, 28, '#a47b7a');
      for (let i = 0; i < 15; i++) rect(193 + i * 17, 308, 2, 28, '#8e6870');
      rect(195, 311, 249, 2, '#c09586'); rect(195, 331, 249, 2, '#c09586');
      const awake = t - state.waveAt < 5;
      const bob = Math.sin(t * 2) > 0 ? 1 : 0;
      rect(266, 300 + bob, 55, 19, '#ca8d64'); rect(272, 295 + bob, 43, 8, '#dca173');
      rect(307, 290 + (awake ? -7 : 0), 25, 24, '#dca173');
      rect(308, 285 + (awake ? -7 : 0), 6, 10, '#dca173'); rect(325, 285 + (awake ? -7 : 0), 6, 10, '#dca173');
      const eyeY = 300 + (awake ? -7 : 0);
      rect(313, eyeY, awake ? 2 : 4, awake ? 3 : 1, '#463342'); rect(324, eyeY, awake ? 2 : 4, awake ? 3 : 1, '#463342');
      rect(320, eyeY + 5, 3, 2, '#8d5255'); rect(259, 310, 19, 8, '#b77a58');
      if (awake) {
        const heartY = 268 - Math.sin(t * 2) * 3;
        rect(315, heartY, 3, 3, accent); rect(320, heartY, 3, 3, accent);
        rect(314, heartY + 2, 10, 3, accent); rect(316, heartY + 5, 6, 2, accent); rect(318, heartY + 7, 2, 2, accent);
      }
      else text('z', 338, 282 - (t * 5 % 12), 9, '#bca7b4');
      // Small unobtrusive signature, never an imitation of Hans's room.
      text('DD  /  AFTER HOURS', 492, 344, 7, '#af9394');
      return canvas;
    }
  };
}
