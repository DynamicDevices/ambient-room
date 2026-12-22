// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Portable adapter coverage. Private actual-scene fixture tests remain separate;
// these units do not establish renderer, source or audience acceptance.
import {configurePythonCiEnvironment} from '../../scripts/python-ci-environment.mjs';
await configurePythonCiEnvironment();
import './aac-copy-timeline.test.mjs';
import './clean-rug.test.mjs';
import './local-frame-window.test.mjs';
import './live-startup-header.test.mjs';
import './native-clock-sample.test.mjs';
import './native-live-admission.test.mjs';
import './native10-live-profile.test.mjs';
import './native-private-source-scope.test.mjs';
import './live-release-fixes.test.mjs';
import './native-cpp.test.mjs';
import './worker-wire-budget.test.mjs';
import './scene-inputs.test.mjs';
import './review-four-fixes.test.mjs';
import './review-six-fixes.test.mjs';
import './review-release-blockers.test.mjs';
import './review-wire-environment.test.mjs';
import './review-final-boundary.test.mjs';
import './review-launch-lifecycle.test.mjs';
import './review-source-startup.test.mjs';
import './review-low-hardening.test.mjs';
