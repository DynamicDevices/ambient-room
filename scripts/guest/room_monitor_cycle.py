# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Validate complete monitor invariance evidence; no capture or live admission.

A cycle receipt is not itself proof of a functioning writer, guest or broadcast.
Every phase must retain its separately qualified source-bound comparison.
"""
from dataclasses import dataclass
import math
from pathlib import Path

from room_animation_assets import _digest, _fields, _json, _read, _sha

GEOMETRY = ('u', 'v', 'lod', 'transfer', 'x', 'y', 'projection')


def validate_phase_report(raw, index, context):
    report = _json(raw)
    _fields(report, 'schema kind phase_index baseline_manifest_sha256 capture_sha256 scene_sha256 '
            'new_phase_references_passed new_phase_max_display_error '
            'new_phase_cube_max_display_error new_phase_cube_channels_over_1 identical_sampling_geometry '
            'coefficient_layout_equal changed_coefficient_planes phase0_predictions phase0_prediction_passed '
            'runtime_phase_guard_unchanged continuous_cycle_qualified live_acceptance')
    if (type(index) is not int or not 0 <= index < 320
            or type(report['schema']) is not int or report['schema'] != 1
            or report['kind'] != 'ambient-room-monitor-light-phase-comparison'
            or type(report['phase_index']) is not int or report['phase_index'] != index
            or any(report[key] != context[key] for key in ('baseline_manifest_sha256', 'scene_sha256'))
            or not _digest(report['capture_sha256'])
            or report['new_phase_references_passed'] is not True
            or type(report['new_phase_max_display_error']) is not int
            or not 0 <= report['new_phase_max_display_error'] <= 1
            or type(report['new_phase_cube_max_display_error']) is not int
            or not 0 <= report['new_phase_cube_max_display_error'] <= 1
            or type(report['new_phase_cube_channels_over_1']) is not int
            or report['new_phase_cube_channels_over_1'] != 0
            or report['coefficient_layout_equal'] is not True
            or report['changed_coefficient_planes'] != []
            or report['phase0_prediction_passed'] is not True
            or report['runtime_phase_guard_unchanged'] is not True
            or report['continuous_cycle_qualified'] is not False
            or report['live_acceptance'] is not False):
        raise ValueError('exact source/phase and unchanged qualified coefficients required')
    geometry = report['identical_sampling_geometry']
    if type(geometry) is not dict or set(geometry) != set(GEOMETRY) or any(value is not True for value in geometry.values()):
        raise ValueError('every sampling/projection array must be byte-identical')
    predictions = report['phase0_predictions']
    if (type(predictions) is not list or any(type(row) is not dict for row in predictions)
            or [row.get('id') for row in predictions] != context['case_ids']):
        raise ValueError('every exact held-out prediction required')
    for row in predictions:
        _fields(row, 'id max_display_error channels_over_1')
        if (type(row['max_display_error']) is not int or not 0 <= row['max_display_error'] <= 1
                or type(row['channels_over_1']) is not int or row['channels_over_1'] != 0):
            raise ValueError('all phase predictions must meet unchanged display bound')
    return report


@dataclass(frozen=True)
class MonitorCycleEvidence:
    manifest_sha256: str
    baseline_manifest_sha256: str
    scene_sha256: str
    geometry_sha256: str
    backend_sha256: str
    metadata_bytes: int

    def phase_index(self, elapsed):
        if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError('finite nonnegative room time required')
        return math.floor((elapsed % 16) * 20 + 1e-8) % 320


def load_monitor_cycle(path, *, expected_sha256, baseline_sha256, expected_scene,
                       expected_geometry, expected_backend, case_ids, max_metadata_bytes):
    """Validate pinned proof BEFORE loading native children or relaxing any phase.

    Caller must independently admit the matching baseline assets/qualification.
    This function validates saved evidence, not new numerical measurements.
    """
    expected = (expected_sha256, baseline_sha256, expected_scene, expected_geometry, expected_backend)
    if (not all(_digest(value) for value in expected) or type(max_metadata_bytes) is not int
            or max_metadata_bytes <= 0 or type(case_ids) is not tuple or len(case_ids) != 12
            or len(set(case_ids)) != 12 or any(type(value) is not str for value in case_ids)):
        raise ValueError('explicit bounded source/baseline/backend cycle configuration required')
    path = Path(path)
    if path.parent.is_symlink():
        raise ValueError('monitor cycle directory symlink refused')
    raw = _read(path, min(max_metadata_bytes, 128 * 1024))
    if _sha(raw) != expected_sha256:
        raise ValueError('monitor cycle identity changed')
    manifest = _json(raw)
    _fields(manifest, 'schema kind synthetic_fixture complete fps period baseline_manifest_sha256 '
            'scene_sha256 geometry_sha256 backend_sha256 case_ids phases runtime_admission guest_acceptance live_acceptance credit')
    if (type(manifest['schema']) is not int or manifest['schema'] != 1
            or manifest['kind'] != 'ambient-room-monitor-response-invariance-cycle'
            or manifest['synthetic_fixture'] is not True or manifest['complete'] is not True
            or type(manifest['fps']) is not int or manifest['fps'] != 20
            or type(manifest['period']) is not int or manifest['period'] != 16
            or manifest['baseline_manifest_sha256'] != baseline_sha256
            or manifest['scene_sha256'] != expected_scene
            or manifest['geometry_sha256'] != expected_geometry
            or manifest['backend_sha256'] != expected_backend
            or manifest['case_ids'] != list(case_ids)
            or manifest['runtime_admission'] is not False
            or manifest['guest_acceptance'] is not False or manifest['live_acceptance'] is not False
            or type(manifest['phases']) is not list or len(manifest['phases']) != 320):
        raise ValueError('complete exact 320-phase monitor proof required')
    total = len(raw)
    captures = set()
    for index, row in enumerate(manifest['phases']):
        _fields(row, 'index file bytes sha256')
        if (type(row['index']) is not int or row['index'] != index
                or row['file'] != f'phase-{index}.json'
                or type(row['bytes']) is not int or not 0 < row['bytes'] <= 64 * 1024
                or not _digest(row['sha256']) or total + row['bytes'] > max_metadata_bytes):
            raise ValueError('ordered bounded distinct phase files required')
        report_raw = _read(path.parent / row['file'], row['bytes'])
        if len(report_raw) != row['bytes'] or _sha(report_raw) != row['sha256']:
            raise ValueError('monitor phase proof changed')
        report = validate_phase_report(report_raw, index, manifest)
        if report['capture_sha256'] in captures:
            raise ValueError('distinct phase capture provenance required')
        captures.add(report['capture_sha256'])
        total += len(report_raw)
    return MonitorCycleEvidence(expected_sha256, baseline_sha256, expected_scene,
                                expected_geometry, expected_backend, total)
