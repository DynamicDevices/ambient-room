// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
//! Measured monitor response; trusted parent owns source and texture admission.
use crate::Result;

pub struct Gather {
    pub indices: Vec<u32>,   // Four flattened mip texels per output sample.
    pub fractions: Vec<f64>, // x/y fractions, measured once by the parent.
}

pub struct TextureSampler {
    pub precision: u8,
    pub transfer: Vec<f64>,
    /// Optional canonical CPU mip decode. Final sampling still uses the
    /// independently measured shader upload transfer above.
    pub mip_transfer: Option<Vec<f64>>,
    /// First nonnegative float bit pattern producing each encoded byte1..255.
    /// Derived using the reference NumPy conversion, not the room gamma curve.
    pub thresholds: Vec<u64>,
    pub base: Vec<f64>,
    pub coefficient: Vec<f64>,
    pub blend: Vec<f64>,
    pub inverse_blend: Vec<f64>,
    pub gathers: [Gather; 2],
}

impl TextureSampler {
    pub fn validate(&self) -> Result<()> {
        let count = self.blend.len();
        let upper = if self.precision == 4 {
            1_f32.to_bits() as u64
        } else {
            1_f64.to_bits()
        };
        if !matches!(self.precision, 4 | 8)
            || count == 0
            || count > 1024 * 1024
            || self.transfer.len() != 256
            || self.transfer[0] != 0.0
            || self.transfer[255] != 1.0
            || self.transfer.iter().any(|v| {
                !v.is_finite()
                    || !(0.0..=1.0).contains(v)
                    || self.precision == 4 && (*v as f32) as f64 != *v
            })
            || self.transfer.windows(2).any(|v| v[0] >= v[1])
            || self.thresholds.len() != 255
            || self.thresholds.iter().any(|v| *v == 0 || *v > upper)
            || self.thresholds.windows(2).any(|v| v[0] >= v[1])
            || self.base.len() != count * 3
            || self.coefficient.len() != count * 3
            || self
                .base
                .iter()
                .any(|v| !v.is_finite() || !(0.0..=65504.0).contains(v))
            || self.coefficient.iter().any(|v| !v.is_finite())
            || self.inverse_blend.len() != count
            || self
                .blend
                .iter()
                .chain(&self.inverse_blend)
                .any(|v| !v.is_finite() || !(0.0..=1.0).contains(v))
            || self
                .blend
                .iter()
                .zip(&self.inverse_blend)
                .any(|(a, b)| (a + b - 1.0).abs() > f32::EPSILON as f64)
        {
            return Err("invalid measured monitor response");
        }
        if let Some(table) = &self.mip_transfer {
            if self.precision != 8
                || table.len() != 256
                || table[0] != 0.0
                || table[255] != 1.0
                || table
                    .iter()
                    .any(|v| !v.is_finite() || !(0.0..=1.0).contains(v))
                || table.windows(2).any(|v| v[0] >= v[1])
            {
                return Err("invalid canonical monitor transfer");
            }
        }
        for (gather, pixels) in self.gathers.iter().zip([160 * 90, 80 * 45]) {
            if gather.indices.len() != count * 4
                || gather.fractions.len() != count * 2
                || gather.indices.iter().any(|i| *i as usize >= pixels)
                || gather
                    .fractions
                    .iter()
                    .any(|v| !v.is_finite() || !(0.0..=1.0).contains(v))
            {
                return Err("invalid measured monitor gather");
            }
        }
        Ok(())
    }

    fn mip(&self, image: &[f64], width: usize, height: usize) -> Vec<f64> {
        let mut output = Vec::with_capacity(width * height * 3 / 4);
        for y in (0..height).step_by(2) {
            for x in (0..width).step_by(2) {
                for c in 0..3 {
                    let a = image[(y * width + x) * 3 + c];
                    let b = image[(y * width + x + 1) * 3 + c];
                    let d = image[((y + 1) * width + x) * 3 + c];
                    let e = image[((y + 1) * width + x + 1) * 3 + c];
                    // NumPy's axes(1,3) reduction is ordered, not pairwise.
                    let bits = if self.precision == 4 {
                        let value = (((a as f32 + b as f32) + d as f32) + e as f32) / 4.0;
                        if value == 0.0 {
                            0
                        } else {
                            value.to_bits() as u64
                        }
                    } else {
                        let value = if self.mip_transfer.is_some() {
                            (a * 0.5 + b * 0.5) * 0.5 + (d * 0.5 + e * 0.5) * 0.5
                        } else {
                            (((a + b) + d) + e) / 4.0
                        };
                        if value == 0.0 {
                            0
                        } else {
                            value.to_bits()
                        }
                    };
                    let code = self
                        .thresholds
                        .partition_point(|threshold| *threshold <= bits);
                    output.push(self.mip_transfer.as_ref().unwrap_or(&self.transfer)[code]);
                }
            }
        }
        output
    }

    fn sample(image: &[f64], gather: &Gather, index: usize, channel: usize) -> f64 {
        let texels = &gather.indices[index * 4..index * 4 + 4];
        let ax = gather.fractions[index * 2];
        let ay = gather.fractions[index * 2 + 1];
        let pixel = |i: usize| image[texels[i] as usize * 3 + channel];
        (pixel(0) * (1.0 - ax) + pixel(1) * ax) * (1.0 - ay)
            + (pixel(2) * (1.0 - ax) + pixel(3) * ax) * ay
    }

    pub fn render(&self, texture: &[u8]) -> Result<Vec<f32>> {
        self.render_with_response(texture, &self.base, &self.coefficient)
    }

    /// Keep measured sampling geometry while a separately admitted lighting
    /// response changes. The parent still owns source/context/phase admission.
    pub fn render_with_response(
        &self,
        texture: &[u8],
        base: &[f64],
        coefficient: &[f64],
    ) -> Result<Vec<f32>> {
        self.validate()?;
        if base.len() != self.base.len()
            || coefficient.len() != self.coefficient.len()
            || base
                .iter()
                .any(|v| !v.is_finite() || !(0.0..=65504.0).contains(v))
            || coefficient.iter().any(|v| !v.is_finite())
        {
            return Err("invalid changing monitor response");
        }
        if texture.len() != 640 * 360 * 3 {
            return Err("invalid monitor artwork");
        }
        let decode = self.mip_transfer.as_ref().unwrap_or(&self.transfer);
        let image: Vec<_> = texture.iter().map(|b| decode[*b as usize]).collect();
        let mip1 = self.mip(&image, 640, 360);
        drop(image);
        let mut mip2 = self.mip(&mip1, 320, 180);
        drop(mip1);
        let mut mip3 = self.mip(&mip2, 160, 90);
        if self.mip_transfer.is_some() {
            // Mip storage is encoded bytes; shader sampling decodes those bytes
            // through the measured GPU transfer, not the mip-generation table.
            for value in mip2.iter_mut().chain(mip3.iter_mut()) {
                let bits = if *value == 0.0 { 0 } else { value.to_bits() };
                let code = self
                    .thresholds
                    .partition_point(|threshold| *threshold <= bits);
                *value = self.transfer[code];
            }
        }
        let mut output = Vec::with_capacity(self.base.len());
        for i in 0..self.blend.len() {
            for c in 0..3 {
                let filtered = Self::sample(&mip2, &self.gathers[0], i, c) * self.inverse_blend[i]
                    + Self::sample(&mip3, &self.gathers[1], i, c) * self.blend[i];
                let value = (base[i * 3 + c] + coefficient[i * 3 + c] * filtered) as f32;
                if !value.is_finite() || !(0.0..=65504.0).contains(&value) {
                    return Err("invalid monitor reconstruction");
                }
                output.push(value);
            }
        }
        Ok(output)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture(precision: u8) -> TextureSampler {
        TextureSampler {
            precision,
            mip_transfer: None,
            transfer: (0..256)
                .map(|i| {
                    if precision == 4 {
                        (i as f32 / 255.0) as f64
                    } else {
                        i as f64 / 255.0
                    }
                })
                .collect(),
            thresholds: (1..256)
                .map(|i| {
                    if precision == 4 {
                        (i as f32 / 255.0).to_bits() as u64
                    } else {
                        (i as f64 / 255.0).to_bits()
                    }
                })
                .collect(),
            base: vec![0.25; 3],
            coefficient: vec![1.0; 3],
            blend: vec![0.5],
            inverse_blend: vec![0.5],
            gathers: [
                Gather {
                    indices: vec![0; 4],
                    fractions: vec![0.0; 2],
                },
                Gather {
                    indices: vec![0; 4],
                    fractions: vec![0.0; 2],
                },
            ],
        }
    }

    #[test]
    fn canonical_transfer_is_explicit_bounded_and_double_precision() {
        let mut sampler = fixture(8);
        sampler.mip_transfer = Some(sampler.transfer.clone());
        assert!(sampler.validate().is_ok());
        assert_eq!(
            sampler.render(&vec![0; 640 * 360 * 3]).unwrap(),
            vec![0.25; 3]
        );
        sampler.mip_transfer.as_mut().unwrap()[42] = f64::NAN;
        assert!(sampler.validate().is_err());
        sampler.mip_transfer = Some(vec![0.0; 256]);
        assert!(sampler.validate().is_err());
        sampler.mip_transfer = Some(sampler.transfer.clone());
        sampler.precision = 4;
        assert!(sampler.validate().is_err());
    }

    #[test]
    fn changing_response_preserves_geometry_and_rejects_bad_radiance() {
        let mut sampler = fixture(8);
        sampler.mip_transfer = Some(sampler.transfer.clone());
        let white = vec![255; 640 * 360 * 3];
        assert_eq!(
            sampler
                .render_with_response(&white, &[0.5; 3], &[0.2; 3])
                .unwrap(),
            vec![0.7_f32; 3]
        );
        assert_eq!(sampler.render(&white).unwrap(), vec![1.25; 3]);
        assert!(sampler
            .render_with_response(&white, &[0.0], &[1.0; 3])
            .is_err());
        assert!(sampler
            .render_with_response(&white, &[f64::NAN; 3], &[1.0; 3])
            .is_err());
        assert!(sampler
            .render_with_response(&white, &[0.0; 3], &[f64::INFINITY; 3])
            .is_err());
        assert!(sampler
            .render_with_response(&white, &[-0.1; 3], &[1.0; 3])
            .is_err());
        assert!(sampler
            .render_with_response(&white, &[0.0; 3], &[-1.0; 3])
            .is_err());
        assert!(sampler
            .render_with_response(&white, &[65504.0; 3], &[65504.0; 3])
            .is_err());
    }

    #[test]
    fn measured_monitor_owns_filter_order_and_refuses_invalid_configuration() {
        for precision in [4, 8] {
            let mut sampler = fixture(precision);
            assert!(sampler.validate().is_ok());
            assert_eq!(
                sampler.render(&vec![255; 640 * 360 * 3]).unwrap(),
                vec![1.25; 3]
            );
            assert_eq!(
                sampler.render(&vec![0; 640 * 360 * 3]).unwrap(),
                vec![0.25; 3]
            );
            sampler.transfer[0] = -0.0;
            assert_eq!(
                sampler.render(&vec![0; 640 * 360 * 3]).unwrap(),
                vec![0.25; 3]
            );
            assert!(sampler.render(&[0]).is_err());
            sampler.coefficient = vec![-1.0; 3];
            assert!(sampler.render(&vec![255; 640 * 360 * 3]).is_err());
            sampler.gathers[0].indices[0] = 160 * 90;
            assert!(sampler.validate().is_err());
        }
    }
}
