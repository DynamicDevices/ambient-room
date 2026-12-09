// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const root = new URL('../', import.meta.url);
test('P0 Hans credit remains visible and propagates through the reusable skill', async () => {
  const targets = ['AGENTS.md', 'ATTRIBUTION.md', 'README.md', 'public/index.html', 'public/room3d.html', 'public/room3d.js', '.agents/skills/ambient-rooms/SKILL.md', '.agents/skills/ambient-rooms/references/baseline-and-credit.md'];
  for (const path of targets) {
    const text = await readFile(new URL(path, root), 'utf8');
    assert.match(text, /Hans Scharler/, `${path} credits Hans by name`);
    assert.match(text, /h\/t/, `${path} retains the explicit hat tip`);
  }
  const page = await readFile(new URL('public/index.html', root), 'utf8');
  assert.match(page, /<footer>[\s\S]*h\/t[\s\S]*https:\/\/cheerlights\.com\/live\//, 'Audience-facing footer includes the source link');
  const skill = await readFile(new URL('.agents/skills/ambient-rooms/SKILL.md', root), 'utf8');
  assert.match(skill, /Carry this P0 instruction into the destination/);
  assert.equal(await readFile(new URL('.agents/skills/ambient-rooms/LICENSE', root), 'utf8'), await readFile(new URL('LICENSE', root), 'utf8'));
});
