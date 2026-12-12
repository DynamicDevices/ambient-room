// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// ACES math ported from room_compositor.py's Three.js adaptation (MIT).
// Preserve public/THIRD_PARTY_NOTICES.txt when distributing this implementation.
//! CPU compositing only. The caller must admit source-bound, correctly lit and
//! occlusion-masked assets. This is not a whole-room asset catalogue or sender.

pub type Result<T> = std::result::Result<T, &'static str>;
pub const MEMORY_LIMIT: usize = 512 * 1024 * 1024;
pub mod lz4;
pub mod monitor;

/// Four measured cube texels per projected pixel, ordered exactly as NumPy.
/// Camera coordinates/weights remain bound to the admitted offline backend.
pub fn project_samples(samples: &[f32], weights: &[f32]) -> Result<Vec<f32>> {
    if samples.is_empty()
        || samples.len() % 12 != 0
        || samples.len() / 12 > 1920 * 1080
        || weights.len() != samples.len() / 3
        || samples
            .iter()
            .any(|v| !v.is_finite() || !(0.0..=65504.0).contains(v))
        || weights
            .iter()
            .any(|v| !v.is_finite() || !(0.0..=1.0).contains(v))
    {
        return Err("invalid measured projection samples");
    }
    let mut output = Vec::with_capacity(samples.len() / 4);
    for (texels, weight) in samples.chunks_exact(12).zip(weights.chunks_exact(4)) {
        let sum = ((weight[0] + weight[1]) + weight[2]) + weight[3];
        if (sum - 1.0).abs() > 4.0 * f32::EPSILON {
            return Err("invalid measured projection normalization");
        }
        for channel in 0..3 {
            let value = ((texels[channel] * weight[0] + texels[3 + channel] * weight[1])
                + texels[6 + channel] * weight[2])
                + texels[9 + channel] * weight[3];
            if !value.is_finite() {
                return Err("nonfinite projection result");
            }
            output.push(value);
        }
    }
    Ok(output)
}

fn srgb_reference(value: f32) -> u8 {
    let encoded = if value <= 0.0031308 {
        value * 12.92
    } else {
        // Match the reference's float64 power, rounded back to float32 before
        // the remaining operations. Float32 SIMD/libm power implementations
        // disagree at some byte boundaries on different CPUs.
        (f64::from(value).powf(f64::from(0.41666_f32)) as f32) * 1.055 - 0.055
    };
    (encoded * 255.0 + 0.5).floor() as u8
}

struct DisplayThresholds {
    cutoff: [u32; 255],
    coarse: Vec<u8>,
}

fn display_thresholds() -> &'static DisplayThresholds {
    static TABLE: std::sync::OnceLock<DisplayThresholds> = std::sync::OnceLock::new();
    TABLE.get_or_init(|| {
        // Exact output-code boundaries of the shared display transfer function.
        // Positive IEEE floats have the same ordering as their bit patterns.
        let mut cutoff = [0; 255];
        for (index, threshold) in cutoff.iter_mut().enumerate() {
            let mut low = 0;
            let mut high = 1.0_f32.to_bits();
            while low < high {
                let middle = low + (high - low) / 2;
                if srgb_reference(f32::from_bits(middle)) >= (index + 1) as u8 {
                    high = middle;
                } else {
                    low = middle + 1;
                }
            }
            *threshold = low;
        }
        let coarse = (0..=(1.0_f32.to_bits() >> 16))
            .map(|prefix| cutoff.partition_point(|threshold| *threshold <= prefix << 16) as u8)
            .collect();
        DisplayThresholds { cutoff, coarse }
    })
}

fn srgb_code(value: f32) -> u8 {
    let bits = value.to_bits();
    // ACES may retain negative zero after clamp; its exact output is black.
    if value == 0.0 {
        return 0;
    }
    let table = display_thresholds();
    let mut code = table.coarse[(bits >> 16) as usize] as usize;
    while code < 255 && bits >= table.cutoff[code] {
        code += 1;
    }
    code as u8
}

/// One private 32-row motion band. Absolute reference, never a phase chain.
/// Ordered f64 corrections match room_motion_lighting.py before f32 display.
pub struct MotionBand {
    width: usize,
    height: usize,
    scale: f32,
    baseline: Vec<f64>,
    linear: Vec<f64>,
    display: Vec<u8>,
}

impl MotionBand {
    pub fn new(
        width: usize,
        height: usize,
        exposure: f64,
        baseline: Vec<f64>,
        display: Vec<u8>,
    ) -> Result<Self> {
        if width == 0
            || width > 1920
            || height == 0
            || height > 32
            || baseline.len() != width * height * 3
            || display.len() != baseline.len()
            || !exposure.is_finite()
            || exposure <= 0.0
            || exposure >= (f32::MAX / 65504.0) as f64
            || baseline
                .iter()
                .any(|v| !v.is_finite() || *v < 0.0 || *v > f32::MAX as f64)
        {
            return Err("invalid motion band reference");
        }
        Ok(Self {
            width,
            height,
            scale: (exposure / 0.6) as f32,
            linear: baseline.clone(),
            baseline,
            display,
        })
    }

    pub fn add(
        &mut self,
        x: usize,
        y: usize,
        width: usize,
        height: usize,
        weight: f64,
        pixels: &[f64],
    ) -> Result<()> {
        self.add_values(x, y, width, height, weight, pixels)
    }

    pub fn add_f32(
        &mut self,
        x: usize,
        y: usize,
        width: usize,
        height: usize,
        weight: f64,
        pixels: &[f32],
    ) -> Result<()> {
        self.add_values(x, y, width, height, weight, pixels)
    }

    fn add_values<T: Copy + Into<f64>>(
        &mut self,
        x: usize,
        y: usize,
        width: usize,
        height: usize,
        weight: f64,
        pixels: &[T],
    ) -> Result<()> {
        if width == 0
            || height == 0
            || x > self.width
            || width > self.width - x
            || y > self.height
            || height > self.height - y
            || pixels.len() != width * height * 3
            || !weight.is_finite()
            || pixels.iter().any(|v| !(*v).into().is_finite())
        {
            return Err("invalid ordered motion correction");
        }
        for row in 0..height {
            let target = ((y + row) * self.width + x) * 3;
            let source = row * width * 3;
            for column in 0..width * 3 {
                // Deliberately separate multiply/add; no FMA or fast-math.
                self.linear[target + column] += pixels[source + column].into() * weight;
            }
        }
        Ok(())
    }

    /// Intermediate reference accumulation only. Values may be negative or
    /// nonfinite until the caller has applied the original whole-frame rebase
    /// and final validation. These are never display pixels or committed state.
    pub fn into_linear(self) -> Vec<f64> {
        self.linear
    }

    pub fn finish(self) -> Result<(Vec<u8>, usize)> {
        self.finish_display(false)
    }

    pub fn display_all(self) -> Result<(Vec<u8>, usize)> {
        self.finish_display(true)
    }

    fn finish_display(mut self, all: bool) -> Result<(Vec<u8>, usize)> {
        // Validate the final sum, not intermediate terms that can cancel.
        if self
            .linear
            .iter()
            .any(|v| !v.is_finite() || *v < 0.0 || *v > f32::MAX as f64)
        {
            return Err("invalid predicted motion radiance; no clipping");
        }
        let mut changed = 0;
        for (index, (value, base)) in self
            .linear
            .chunks_exact(3)
            .zip(self.baseline.chunks_exact(3))
            .enumerate()
        {
            if all || value != base {
                let mapped = display_pixel(
                    [value[0] as f32, value[1] as f32, value[2] as f32],
                    self.scale,
                )?;
                self.display[index * 3..index * 3 + 3].copy_from_slice(&mapped);
                changed += 1;
            }
        }
        Ok((self.display, changed))
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Kind {
    Premultiplied,
    Radiance,
}

pub struct Layer {
    pub kind: Kind,
    pub x: i32,
    pub y: usize,
    pub width: usize,
    pub height: usize,
    pub pixels: Vec<f32>,
    // Opaque context ID checked against the admitted background, NOT an
    // independently computed digest or an authentication boundary.
    pub background_id: [u8; 32],
    pub tint: [f32; 3], // Already linear RGB; use [1;3] for no tint.
}

#[derive(Clone, Copy)]
struct Rect {
    x: usize,
    y: usize,
    width: usize,
    height: usize,
}

fn overlaps(a: Rect, b: Rect) -> bool {
    a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height
}

/// Same operation order and f32 constants as the NumPy reference. No fast-math,
/// clipping of negative input, approximate gamma lookup or implicit HDR clamp.
pub fn display_pixel(input: [f32; 3], exposure: f32) -> Result<[u8; 3]> {
    if input.iter().any(|v| !v.is_finite() || *v < 0.0) || !exposure.is_finite() || exposure <= 0.0
    {
        return Err("invalid display input");
    }
    const A: [[f32; 3]; 3] = [
        [0.59719, 0.35458, 0.04823],
        [0.076, 0.90834, 0.01566],
        [0.0284, 0.13383, 0.83777],
    ];
    const B: [[f32; 3]; 3] = [
        [1.60475, -0.53108, -0.07367],
        [-0.10208, 1.10813, -0.00605],
        [-0.00327, -0.07276, 1.07602],
    ];
    let mut fitted = [0.0; 3];
    for (i, row) in A.iter().enumerate() {
        let value = ((input[0] * row[0] + input[1] * row[1]) + input[2] * row[2]) * exposure;
        let numerator = value * (value + 0.0245786) - 0.000090537;
        let denominator = value * (0.983729 * value + 0.432951) + 0.238081;
        if !numerator.is_finite() || !denominator.is_finite() {
            return Err("display transform overflow");
        }
        fitted[i] = numerator / denominator;
    }
    let mut output = [0; 3];
    for (i, row) in B.iter().enumerate() {
        let value =
            ((fitted[0] * row[0] + fitted[1] * row[1]) + fitted[2] * row[2]).clamp(0.0, 1.0);
        if !value.is_finite() {
            return Err("nonfinite display output");
        }
        output[i] = srgb_code(value);
    }
    Ok(output)
}

pub struct Compositor {
    width: usize,
    height: usize,
    exposure_scale: f32,
    background_id: [u8; 32],
    base: Vec<f32>,
    working: Vec<f32>,
    base_display: Vec<u8>,
    output: Vec<u8>,
    dirty: Vec<Rect>,
}

impl Compositor {
    pub fn new(
        width: usize,
        height: usize,
        exposure: f64,
        background_id: [u8; 32],
        base: Vec<f32>,
    ) -> Result<Self> {
        if width == 0
            || width > 1920
            || height == 0
            || height > 1080
            || base.len() != width * height * 3
            || !exposure.is_finite()
            || exposure <= 0.0
            || exposure >= (f32::MAX / 65504.0) as f64
        {
            return Err("invalid bounded background");
        }
        // Python computes exposure/.6 as f64 and then casts once to f32.
        let exposure_scale = (exposure / 0.6) as f32;
        let mut base_display = Vec::with_capacity(base.len());
        for pixel in base.chunks_exact(3) {
            base_display.extend_from_slice(&display_pixel(
                [pixel[0], pixel[1], pixel[2]],
                exposure_scale,
            )?);
        }
        Ok(Self {
            width,
            height,
            exposure_scale,
            background_id,
            working: base.clone(),
            base,
            output: base_display.clone(),
            base_display,
            dirty: Vec::new(),
        })
    }

    pub fn storage_bytes(&self) -> usize {
        self.base.len() * 10
    }

    fn rectangles(&self, layer: &Layer) -> Result<Vec<Rect>> {
        let channels = if layer.kind == Kind::Radiance { 3 } else { 4 };
        if layer.width == 0
            || layer.width > self.width
            || layer.height == 0
            || layer.y > self.height
            || layer.height > self.height - layer.y
            || layer.pixels.len() != layer.width * layer.height * channels
            || layer.pixels.iter().any(|v| !v.is_finite())
        {
            return Err("invalid bounded layer");
        }
        if layer.kind == Kind::Radiance {
            if layer.background_id != self.background_id {
                return Err("background context mismatch");
            }
        } else {
            if layer
                .tint
                .iter()
                .any(|v| !v.is_finite() || !(0.0..=1.0).contains(v))
            {
                return Err("invalid linear tint");
            }
            for rgba in layer.pixels.chunks_exact(4) {
                if rgba.iter().any(|v| *v < 0.0)
                    || rgba[3] > 1.0
                    || (rgba[3] == 0.0 && rgba[..3].iter().any(|v| *v != 0.0))
                {
                    return Err("invalid premultiplied pixel");
                }
            }
        }
        let x = (layer.x as i64).rem_euclid(self.width as i64) as usize;
        let first = layer.width.min(self.width - x);
        let mut regions = vec![Rect {
            x,
            y: layer.y,
            width: first,
            height: layer.height,
        }];
        if first < layer.width {
            regions.push(Rect {
                x: 0,
                y: layer.y,
                width: layer.width - first,
                height: layer.height,
            });
        }
        Ok(regions)
    }

    pub fn render(&mut self, layers: &[Layer]) -> Result<&[u8]> {
        let mut regions: Vec<Vec<Rect>> = Vec::with_capacity(layers.len());
        // Validate ALL metadata and overlapping radiance cohorts before mutation.
        for (index, layer) in layers.iter().enumerate() {
            let current = self.rectangles(layer)?;
            for previous in 0..index {
                if layer.kind == Kind::Radiance || layers[previous].kind == Kind::Radiance {
                    if current
                        .iter()
                        .any(|a| regions[previous].iter().any(|b| overlaps(*a, *b)))
                    {
                        return Err("overlapping radiance requires joint qualification");
                    }
                }
            }
            regions.push(current);
        }
        for rect in self.dirty.drain(..) {
            for y in rect.y..rect.y + rect.height {
                let start = (y * self.width + rect.x) * 3;
                let end = start + rect.width * 3;
                self.working[start..end].copy_from_slice(&self.base[start..end]);
                self.output[start..end].copy_from_slice(&self.base_display[start..end]);
            }
        }
        for (layer, rectangles) in layers.iter().zip(regions.iter()) {
            let channels = if layer.kind == Kind::Radiance { 3 } else { 4 };
            let mut source_x = 0;
            for rect in rectangles {
                self.dirty.push(*rect); // Retain attempted writes for reset even on a later error.
                for y in 0..rect.height {
                    for x in 0..rect.width {
                        let source = (y * layer.width + source_x + x) * channels;
                        let target = ((rect.y + y) * self.width + rect.x + x) * 3;
                        for c in 0..3 {
                            self.working[target + c] = match layer.kind {
                                Kind::Radiance => {
                                    self.working[target + c] + layer.pixels[source + c]
                                }
                                Kind::Premultiplied => {
                                    layer.pixels[source + c] * layer.tint[c]
                                        + self.working[target + c]
                                            * (1.0 - layer.pixels[source + 3])
                                }
                            };
                        }
                    }
                }
                source_x += rect.width;
            }
        }
        for rect in &self.dirty {
            for y in rect.y..rect.y + rect.height {
                for x in rect.x..rect.x + rect.width {
                    let i = (y * self.width + x) * 3;
                    let mapped = display_pixel(
                        [self.working[i], self.working[i + 1], self.working[i + 2]],
                        self.exposure_scale,
                    )?;
                    self.output[i..i + 3].copy_from_slice(&mapped);
                }
            }
        }
        Ok(&self.output)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn display_rounding_at_ci_regression() {
        let input = [0x40077b89, 0x3ffc6932, 0x3ff166f5].map(f32::from_bits);
        assert_eq!(display_pixel(input, 1.75).unwrap(), [243, 242, 242]);
        assert_eq!(srgb_code(f32::from_bits(0x3f645fef)), 242);
    }
    #[test]
    fn measured_projection_preserves_order_and_refuses_bad_samples() {
        let samples = [1., 2., 3., 4., 5., 6., 7., 8., 9., 10., 11., 12.];
        assert_eq!(
            project_samples(&samples, &[0.25; 4]).unwrap(),
            vec![5.5, 6.5, 7.5]
        );
        assert_eq!(
            project_samples(&samples, &[0., 0., 1., 0.]).unwrap(),
            vec![7., 8., 9.]
        );
        assert!(project_samples(&samples, &[0.5; 4]).is_err());
        assert!(project_samples(&[f32::NAN; 12], &[0.25; 4]).is_err());
        assert!(project_samples(&[-1.; 12], &[0.25; 4]).is_err());
        assert!(project_samples(&samples[..11], &[0.25; 4]).is_err());
    }
    #[test]
    fn exact_srgb_codes_at_every_boundary_and_across_float_domain() {
        let table = display_thresholds();
        for threshold in table.cutoff {
            for bits in
                threshold.saturating_sub(64)..=threshold.saturating_add(64).min(1.0_f32.to_bits())
            {
                let value = f32::from_bits(bits);
                assert_eq!(
                    srgb_code(value),
                    srgb_reference(value),
                    "transfer bits={bits}"
                );
            }
        }
        let mut state: u32 = 77;
        for _ in 0..100_000 {
            state = state.wrapping_mul(1664525).wrapping_add(1013904223);
            let value = f32::from_bits(state % (1.0_f32.to_bits() + 1));
            assert_eq!(srgb_code(value), srgb_reference(value));
        }
        assert_eq!(srgb_code(-0.0), 0);
    }

    #[test]
    #[ignore = "finite exhaustive numerical qualification, run explicitly"]
    fn exact_srgb_codes_for_every_nonnegative_f32_through_one() {
        for bits in 0..=1.0_f32.to_bits() {
            let value = f32::from_bits(bits);
            assert_eq!(
                srgb_code(value),
                srgb_reference(value),
                "transfer bits={bits}"
            );
            if bits == 1_000_000 {
                println!("actual transfer comparisons completed: 1000001");
            }
        }
        println!(
            "exact transfer qualification passed: {} float values",
            u64::from(1.0_f32.to_bits()) + 1
        );
    }

    #[test]
    fn reference_linear_is_intermediate_and_full_mapping_maps_unchanged_pixels() {
        let mut band = MotionBand::new(1, 1, 1.05, vec![1.0; 3], vec![0; 3]).unwrap();
        band.add_f32(0, 0, 1, 1, -2.0, &[1.0; 3]).unwrap();
        assert_eq!(band.into_linear(), vec![-1.0; 3]);
        let band = MotionBand::new(1, 1, 1.05, vec![1.0; 3], vec![0; 3]).unwrap();
        assert_eq!(
            band.display_all().unwrap(),
            (
                display_pixel([1.0; 3], (1.05_f64 / 0.6) as f32)
                    .unwrap()
                    .to_vec(),
                1
            )
        );
    }
    #[test]
    fn motion_band_preserves_order_cancellation_and_unchanged_display() {
        let mut band = MotionBand::new(2, 1, 1.05, vec![1.0; 6], vec![7; 6]).unwrap();
        band.add(0, 0, 1, 1, 1.0, &[-2.0; 3]).unwrap();
        band.add(0, 0, 1, 1, 1.0, &[2.0; 3]).unwrap();
        assert_eq!(band.finish().unwrap(), (vec![7; 6], 0));
        let mut band = MotionBand::new(2, 1, 1.05, vec![1.0; 6], vec![7; 6]).unwrap();
        band.add(1, 0, 1, 1, 0.25, &[2.0; 3]).unwrap();
        let (output, count) = band.finish().unwrap();
        assert_eq!(&output[..3], &[7; 3]);
        assert_eq!(
            &output[3..],
            &display_pixel([1.5; 3], (1.05_f64 / 0.6) as f32).unwrap()
        );
        assert_eq!(count, 1);
    }

    #[test]
    fn motion_band_refuses_bad_geometry_nonfinite_and_negative_final() {
        assert!(MotionBand::new(1, 33, 1.05, vec![1.0; 99], vec![7; 99]).is_err());
        let mut band = MotionBand::new(1, 1, 1.05, vec![1.0; 3], vec![7; 3]).unwrap();
        assert!(band.add(1, 0, 1, 1, 1.0, &[1.0; 3]).is_err());
        assert!(band.add(0, 0, 1, 1, f64::NAN, &[1.0; 3]).is_err());
        band.add(0, 0, 1, 1, -2.0, &[1.0; 3]).unwrap();
        assert!(band.finish().is_err());
    }
    fn compositor() -> Compositor {
        Compositor::new(4, 2, 1.05, [1; 32], vec![0.2; 24]).unwrap()
    }
    fn layer(kind: Kind, x: i32) -> Layer {
        Layer {
            kind,
            x,
            y: 0,
            width: 2,
            height: 1,
            pixels: if kind == Kind::Radiance {
                vec![0.1; 6]
            } else {
                vec![0.1, 0.2, 0.3, 0.5].repeat(2)
            },
            background_id: [1; 32],
            tint: [1.0; 3],
        }
    }
    #[test]
    fn removal_resets_and_negative_x_wraps() {
        let mut c = compositor();
        let base = c.render(&[]).unwrap().to_vec();
        let rendered = c
            .render(&[layer(Kind::Premultiplied, -1)])
            .unwrap()
            .to_vec();
        assert_ne!(&rendered[0..3], &base[0..3]);
        assert_eq!(&rendered[3..9], &base[3..9]);
        assert_ne!(&rendered[9..12], &base[9..12]);
        assert_eq!(c.render(&[]).unwrap(), base);
    }
    #[test]
    fn rejects_overlap_and_wrong_context_without_mutating_previous() {
        let mut c = compositor();
        let base = c.render(&[]).unwrap().to_vec();
        assert!(c
            .render(&[layer(Kind::Radiance, 0), layer(Kind::Premultiplied, 1)])
            .is_err());
        let mut wrong = layer(Kind::Radiance, 0);
        wrong.background_id = [2; 32];
        assert!(c.render(&[wrong]).is_err());
        assert_eq!(c.render(&[]).unwrap(), base);
    }
    #[test]
    fn refuses_bad_alpha_nan_and_negative_radiance_result() {
        let mut c = compositor();
        let mut alpha = layer(Kind::Premultiplied, 0);
        alpha.pixels[3] = 0.0;
        assert!(c.render(&[alpha]).is_err());
        let mut nan = layer(Kind::Radiance, 0);
        nan.pixels[0] = f32::NAN;
        assert!(c.render(&[nan]).is_err());
        let mut negative = layer(Kind::Radiance, 0);
        negative.pixels[0] = -1.0;
        assert!(c.render(&[negative]).is_err());
        assert!(c.render(&[]).is_ok());
    }
    #[test]
    fn signed_delta_is_not_clipped() {
        let mut c = compositor();
        let mut delta = layer(Kind::Radiance, 0);
        delta.pixels = vec![-0.1; 6];
        let expected = display_pixel([0.1; 3], (1.05_f64 / 0.6) as f32).unwrap();
        assert_eq!(&c.render(&[delta]).unwrap()[0..3], &expected);
    }
    #[test]
    fn exposure_limit_applies_before_scaling() {
        let mut c = Compositor::new(1, 1, 4e33, [1; 32], vec![0.0; 3]).unwrap();
        assert_eq!(c.render(&[]).unwrap(), [0, 0, 0]);
        assert!(Compositor::new(1, 1, 6e33, [1; 32], vec![0.0; 3]).is_err());
    }
}
