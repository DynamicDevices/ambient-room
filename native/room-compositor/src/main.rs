// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
//! Explicit private-pipe diagnostic. No asset admission, MQTT, clocks or encoder.
use ambient_room_compositor::monitor::{Gather, TextureSampler};
use ambient_room_compositor::{project_samples, Compositor, Kind, Layer, MotionBand, MEMORY_LIMIT};
use std::io::{self, Read, Write};
use std::fs::File;
use std::os::fd::FromRawFd;
use std::os::unix::fs::FileExt;

#[cfg(not(target_endian = "little"))]
compile_error!("This diagnostic wire reader requires the approved little-endian target");

fn exact<const N: usize>(input: &mut impl Read) -> io::Result<[u8; N]> {
    let mut value = [0; N];
    input.read_exact(&mut value)?;
    Ok(value)
}
fn u32le(input: &mut impl Read) -> io::Result<u32> {
    Ok(u32::from_le_bytes(exact(input)?))
}
fn floats(input: &mut impl Read, count: usize) -> io::Result<Vec<f32>> {
    let mut values = vec![0_f32; count];
    // f32 accepts every bit pattern. Storage is owned, initialized, aligned and
    // exclusively borrowed for this exact-length byte read. Endianness is gated.
    let bytes =
        unsafe { std::slice::from_raw_parts_mut(values.as_mut_ptr().cast::<u8>(), count * 4) };
    input.read_exact(bytes)?;
    Ok(values)
}
fn bad() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid compositor request")
}

fn doubles(input: &mut impl Read, count: usize) -> io::Result<Vec<f64>> {
    let mut values = vec![0_f64; count];
    // Same owned, initialized exclusive byte-read contract as floats(). Callers
    // bound counts before this read: 1920x32 RGB bands or fixed monitor arrays
    // with at most1024x1024 output samples. Endian is gated above.
    let bytes =
        unsafe { std::slice::from_raw_parts_mut(values.as_mut_ptr().cast::<u8>(), count * 8) };
    input.read_exact(bytes)?;
    Ok(values)
}

fn band_loop(reference: bool) -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    if exact::<8>(&mut input)? != *(if reference { b"ARREF001" } else { b"ARBAND01" }) {
        return Err(bad());
    }
    let exposure = f64::from_le_bytes(exact(&mut input)?);
    if !exposure.is_finite() || exposure <= 0.0 || exposure >= (f32::MAX / 65504.0) as f64 {
        return Err(bad());
    }
    output.write_all(if reference { b"ARRREADY" } else { b"ARBREADY" })?;
    output.flush()?;
    band_requests(&mut input, &mut output, reference, exposure)
}

fn band_requests(mut input: &mut impl Read, output: &mut impl Write,
                 reference: bool, exposure: f64) -> io::Result<()> {
    loop {
        let mut first = [0];
        if input.read(&mut first)? == 0 {
            return Ok(());
        }
        let rest = exact::<3>(&mut input)?;
        let width = u32::from_le_bytes([first[0], rest[0], rest[1], rest[2]]) as usize;
        let height = u32le(&mut input)? as usize;
        let count = u32le(&mut input)? as usize;
        // The admitted lighting basis has 28 coefficient planes per32-row band.
        if width == 0 || width > 1920 || height == 0 || height > 32 || count > 28 {
            return Err(bad());
        }
        let n = width * height * 3;
        let baseline = doubles(&mut input, n)?;
        let mut display = vec![0; n];
        input.read_exact(&mut display)?;
        let mut band =
            MotionBand::new(width, height, exposure, baseline, display).map_err(|_| bad())?;
        let mut received = 0;
        loop {
            match exact::<1>(&mut input)?[0] {
                0 => {
                    // Discard the private partial band after parent asset failure.
                    output.write_all(b"ARBRESET")?;
                    output.flush()?;
                    break;
                }
                2 => {
                    if received != count {
                        return Err(bad());
                    }
                    if reference {
                        // Private intermediate f64 values; Python preserves its
                        // whole-frame rebase and final admission before mapping.
                        let values = band.into_linear();
                        // Initialized owned f64 bytes, immutable and alive
                        // through the bulk write; endian is gated above.
                        // Avoid per-byte Vec growth and a second band buffer.
                        let bytes = unsafe {
                            std::slice::from_raw_parts(
                                values.as_ptr().cast::<u8>(),
                                values.len() * 8,
                            )
                        };
                        output.write_all(bytes)?;
                        output.flush()?;
                        break;
                    }
                    let (frame, changed) = band.finish().map_err(|_| bad())?;
                    output.write_all(&(changed as u32).to_le_bytes())?;
                    output.write_all(&frame)?;
                    output.flush()?;
                    break;
                }
                3 if reference && received == count => {
                    let (frame, changed) = band.display_all().map_err(|_| bad())?;
                    output.write_all(&(changed as u32).to_le_bytes())?;
                    output.write_all(&frame)?;
                    output.flush()?;
                    break;
                }
                1 if received < count => {
                    let x = u32le(&mut input)? as usize;
                    let y = u32le(&mut input)? as usize;
                    let w = u32le(&mut input)? as usize;
                    let h = u32le(&mut input)? as usize;
                    let weight = f64::from_le_bytes(exact(&mut input)?);
                    if w == 0
                        || h == 0
                        || x > width
                        || w > width - x
                        || y > height
                        || h > height - y
                    {
                        return Err(bad());
                    }
                    let pixels = doubles(&mut input, w * h * 3)?;
                    band.add(x, y, w, h, weight, &pixels).map_err(|_| bad())?;
                    received += 1;
                }
                5 if received < count => {
                    let x = u32le(&mut input)? as usize;
                    let y = u32le(&mut input)? as usize;
                    let w = u32le(&mut input)? as usize;
                    let h = u32le(&mut input)? as usize;
                    let weight = f64::from_le_bytes(exact(&mut input)?);
                    let compressed = u32le(&mut input)? as usize;
                    if w == 0
                        || h == 0
                        || x > width
                        || w > width - x
                        || y > height
                        || h > height - y
                        || !weight.is_finite()
                    {
                        return Err(bad());
                    }
                    let raw = w * h * 3 * 8;
                    if compressed == 0 || compressed > raw + raw / 255 + 16 {
                        return Err(bad());
                    }
                    let mut encoded = vec![0; compressed];
                    input.read_exact(&mut encoded)?;
                    let mut decoded = vec![0; raw];
                    ambient_room_compositor::lz4::decode(&encoded, &mut decoded)
                        .map_err(|_| bad())?;
                    let pixels: Vec<f64> = decoded
                        .chunks_exact(8)
                        .map(|bytes| f64::from_le_bytes(bytes.try_into().unwrap()))
                        .collect();
                    band.add(x, y, w, h, weight, &pixels).map_err(|_| bad())?;
                    received += 1;
                }
                4 if reference && received < count => {
                    let x = u32le(&mut input)? as usize;
                    let y = u32le(&mut input)? as usize;
                    let w = u32le(&mut input)? as usize;
                    let h = u32le(&mut input)? as usize;
                    let weight = f64::from_le_bytes(exact(&mut input)?);
                    if w == 0
                        || h == 0
                        || x > width
                        || w > width - x
                        || y > height
                        || h > height - y
                    {
                        return Err(bad());
                    }
                    let pixels = floats(&mut input, w * h * 3)?;
                    band.add_f32(x, y, w, h, weight, &pixels)
                        .map_err(|_| bad())?;
                    received += 1;
                }
                _ => return Err(bad()),
            }
        }
    }
}

// Anonymous inherited memory file: pixel payloads do not traverse small pipes.
// Independent positioned cursors avoid shared-fd seek races. The control pipe
// still synchronizes ownership; the parent never reuses a submitted buffer.
struct BandFile<'a> {
    file: &'a File,
    position: u64,
    limit: u64,
}
impl Read for BandFile<'_> {
    fn read(&mut self, data: &mut [u8]) -> io::Result<usize> {
        let length = data.len().min((self.limit - self.position) as usize);
        let n = self.file.read_at(&mut data[..length], self.position)?;
        self.position += n as u64;
        Ok(n)
    }
}
impl Write for BandFile<'_> {
    fn write(&mut self, data: &[u8]) -> io::Result<usize> {
        if data.len() as u64 > self.limit - self.position { return Err(bad()); }
        let n = self.file.write_at(data, self.position)?;
        self.position += n as u64;
        Ok(n)
    }
    fn flush(&mut self) -> io::Result<()> { Ok(()) }
}

fn shared_band_loop(fd: i32, reference: bool) -> io::Result<()> {
    if fd <= 2 { return Err(bad()); }
    // The fd is explicitly inherited by this private diagnostic invocation.
    let file = unsafe { File::from_raw_fd(fd) };
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() != 48*1024*1024 { return Err(bad()); }
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    if exact::<8>(&mut input)? != if reference { *b"ARREF001" } else { *b"ARBAND01" } { return Err(bad()); }
    let exposure = f64::from_le_bytes(exact(&mut input)?);
    if !exposure.is_finite() || exposure <= 0.0 || exposure >= (f32::MAX / 65504.0) as f64 {
        return Err(bad());
    }
    output.write_all(if reference { b"ARRREADY" } else { b"ARBREADY" })?;
    output.flush()?;
    loop {
        let mut first = [0];
        if input.read(&mut first)? == 0 { return Ok(()); }
        let rest = exact::<3>(&mut input)?;
        let length = u32::from_le_bytes([first[0],rest[0],rest[1],rest[2]]) as u64;
        if length == 0 || length > metadata.len() { return Err(bad()); }
        let reader = BandFile { file: &file, position: 0, limit: length };
        let mut reader = io::BufReader::with_capacity(64*1024, reader);
        let mut writer = BandFile { file: &file, position: 0, limit: 32*1920*3*8 };
        band_requests(&mut reader, &mut writer, reference, exposure)?;
        if reader.into_inner().position != length || writer.position == 0 { return Err(bad()); }
        output.write_all(&(writer.position as u32).to_le_bytes())?;
        output.flush()?;
    }
}

fn projection_loop() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    if exact::<8>(&mut input)? != *b"ARPRJ001" {
        return Err(bad());
    }
    output.write_all(b"ARPREADY")?;
    output.flush()?;
    loop {
        let mut first = [0];
        if input.read(&mut first)? == 0 {
            return Ok(());
        }
        let rest = exact::<3>(&mut input)?;
        let count = u32::from_le_bytes([first[0], rest[0], rest[1], rest[2]]) as usize;
        if count == 0 || count > 1920 * 1080 {
            return Err(bad());
        }
        let samples = floats(&mut input, count * 12)?;
        let weights = floats(&mut input, count * 4)?;
        let values = project_samples(&samples, &weights).map_err(|_| bad())?;
        // Owned, initialized f32 storage remains immutable and alive during
        // bulk output. Endian is gated; no untrusted count reaches this cast.
        let bytes =
            unsafe { std::slice::from_raw_parts(values.as_ptr().cast::<u8>(), values.len() * 4) };
        output.write_all(bytes)?;
        output.flush()?;
    }
}

fn main_loop() -> io::Result<()> {
    if std::env::args().skip(1).collect::<Vec<_>>() == ["--diagnostic-monitor-stdio"] {
        return monitor_loop(false, false);
    }
    if std::env::args().skip(1).collect::<Vec<_>>() == ["--diagnostic-canonical-monitor-stdio"] {
        return monitor_loop(true, false);
    }
    if std::env::args().skip(1).collect::<Vec<_>>() == ["--diagnostic-dynamic-monitor-stdio"] {
        return monitor_loop(true, true);
    }
    if std::env::args().skip(1).collect::<Vec<_>>() == ["--diagnostic-project-stdio"] {
        return projection_loop();
    }
    if std::env::args().skip(1).collect::<Vec<_>>() == ["--diagnostic-band-stdio"] {
        return band_loop(false);
    }
    if std::env::args().skip(1).collect::<Vec<_>>() == ["--diagnostic-reference-stdio"] {
        return band_loop(true);
    }
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() == 2 && args[0] == "--diagnostic-reference-shared-stdio" {
        return shared_band_loop(args[1].parse().map_err(|_| bad())?, true);
    }
    if args.len() == 2 && args[0] == "--diagnostic-band-shared-stdio" {
        return shared_band_loop(args[1].parse().map_err(|_| bad())?, false);
    }
    if std::env::args().skip(1).collect::<Vec<_>>() != ["--diagnostic-stdio"] {
        return Err(bad());
    }
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    if exact::<8>(&mut input)? != *b"ARSPRS01" {
        return Err(bad());
    }
    let width = u32le(&mut input)? as usize;
    let height = u32le(&mut input)? as usize;
    if width == 0 || width > 1920 || height == 0 || height > 1080 {
        return Err(bad());
    }
    let exposure = f64::from_le_bytes(exact(&mut input)?);
    let background = exact::<32>(&mut input)?;
    let base = floats(&mut input, width * height * 3)?;
    let mut compositor =
        Compositor::new(width, height, exposure, background, base).map_err(|_| bad())?;
    output.write_all(b"ARREADY1")?;
    output.flush()?;
    loop {
        let mut first = [0];
        if input.read(&mut first)? == 0 {
            return Ok(());
        }
        let remaining = exact::<3>(&mut input)?;
        let count =
            u32::from_le_bytes([first[0], remaining[0], remaining[1], remaining[2]]) as usize;
        let metadata = count
            .checked_mul(std::mem::size_of::<Layer>())
            .ok_or_else(bad)?;
        let mut allocated = compositor
            .storage_bytes()
            .checked_add(metadata)
            .ok_or_else(bad)?;
        if allocated > MEMORY_LIMIT {
            return Err(bad());
        }
        let mut layers = Vec::new();
        for _ in 0..count {
            let kind = match exact::<1>(&mut input)?[0] {
                0 => Kind::Premultiplied,
                1 => Kind::Radiance,
                _ => return Err(bad()),
            };
            let x = i32::from_le_bytes(exact(&mut input)?);
            let y = u32le(&mut input)? as usize;
            let w = u32le(&mut input)? as usize;
            let h = u32le(&mut input)? as usize;
            if w == 0 || w > width || h == 0 || y > height || h > height - y {
                return Err(bad());
            }
            let id = exact::<32>(&mut input)?;
            let tint = [
                f32::from_le_bytes(exact(&mut input)?),
                f32::from_le_bytes(exact(&mut input)?),
                f32::from_le_bytes(exact(&mut input)?),
            ];
            let n = w * h * if kind == Kind::Radiance { 3 } else { 4 };
            allocated = allocated.checked_add(n * 4).ok_or_else(bad)?;
            if allocated > MEMORY_LIMIT {
                return Err(bad());
            }
            layers.push(Layer {
                kind,
                x,
                y,
                width: w,
                height: h,
                background_id: id,
                tint,
                pixels: floats(&mut input, n)?,
            });
        }
        let frame = compositor.render(&layers).map_err(|_| bad())?;
        output.write_all(frame)?;
        output.flush()?;
    }
}

fn monitor_loop(canonical: bool, dynamic: bool) -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    if exact::<8>(&mut input)?
        != if dynamic {
            *b"ARMTX003"
        } else if canonical {
            *b"ARMTX002"
        } else {
            *b"ARMTX001"
        }
    {
        return Err(bad());
    }
    let count = u32le(&mut input)? as usize;
    let precision = exact::<1>(&mut input)?[0];
    if count == 0 || count > 1024 * 1024 || !matches!(precision, 4 | 8) {
        return Err(bad());
    }
    let transfer = doubles(&mut input, 256)?;
    let mip_transfer = if canonical {
        Some(doubles(&mut input, 256)?)
    } else {
        None
    };
    let thresholds = (0..255)
        .map(|_| exact::<8>(&mut input).map(u64::from_le_bytes))
        .collect::<io::Result<Vec<_>>>()?;
    let base = doubles(&mut input, count * 3)?;
    let coefficient = doubles(&mut input, count * 3)?;
    let blend = doubles(&mut input, count)?;
    let inverse_blend = doubles(&mut input, count)?;
    let mut gather = || -> io::Result<Gather> {
        let mut indices = vec![0_u32; count * 4];
        // Owned, initialized integers and exact byte length; little-endian gated.
        let bytes = unsafe {
            std::slice::from_raw_parts_mut(indices.as_mut_ptr().cast::<u8>(), count * 16)
        };
        input.read_exact(bytes)?;
        Ok(Gather {
            indices,
            fractions: doubles(&mut input, count * 2)?,
        })
    };
    let sampler = TextureSampler {
        precision,
        transfer,
        mip_transfer,
        thresholds,
        base,
        coefficient,
        blend,
        inverse_blend,
        gathers: [gather()?, gather()?],
    };
    sampler.validate().map_err(|_| bad())?;
    output.write_all(b"ARMTXRDY")?;
    output.flush()?;
    let mut texture = vec![0_u8; 640 * 360 * 3];
    loop {
        let values = if dynamic {
            let mut tag = [0];
            if input.read(&mut tag)? == 0 {
                return Ok(());
            }
            if tag[0] != 1 {
                return Err(bad());
            }
            let base = doubles(&mut input, count * 3)?;
            let coefficient = doubles(&mut input, count * 3)?;
            input.read_exact(&mut texture)?;
            sampler
                .render_with_response(&texture, &base, &coefficient)
                .map_err(|_| bad())?
        } else {
            if input.read(&mut texture[..1])? == 0 {
                return Ok(());
            }
            input.read_exact(&mut texture[1..])?;
            sampler.render(&texture).map_err(|_| bad())?
        };
        // Immutable owned float32 output, no uninitialized bytes or dangling view.
        let bytes =
            unsafe { std::slice::from_raw_parts(values.as_ptr().cast::<u8>(), values.len() * 4) };
        output.write_all(bytes)?;
        output.flush()?;
    }
}
fn main() {
    if main_loop().is_err() {
        eprintln!("compositor: invalid or incomplete diagnostic request");
        std::process::exit(1);
    }
}
