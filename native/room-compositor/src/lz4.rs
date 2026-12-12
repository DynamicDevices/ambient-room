// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
//! Bounded independent LZ4 blocks. Caller owns hash and source admission.
//! No dictionaries, frame containers, allocations from an embedded length,
//! unsafe copies or partial output publication. Geometry fixes output length.

fn length(input: &[u8], cursor: &mut usize, initial: usize) -> crate::Result<usize> {
    let mut size = initial;
    if initial == 15 {
        loop {
            let extra = *input.get(*cursor).ok_or("truncated LZ4 length")? as usize;
            *cursor += 1;
            size = size.checked_add(extra).ok_or("LZ4 length overflow")?;
            if extra != 255 {
                break;
            }
        }
    }
    Ok(size)
}

pub fn decode(input: &[u8], output: &mut [u8]) -> crate::Result<()> {
    if input.is_empty() || output.is_empty() || output.len() > 1920 * 32 * 3 * 8 {
        return Err("bounded nonempty LZ4 block required");
    }
    let (mut cursor, mut written) = (0, 0);
    let mut last_match = None;
    while cursor < input.len() {
        let token = input[cursor];
        cursor += 1;
        let literals = length(input, &mut cursor, (token >> 4) as usize)?;
        if literals > input.len() - cursor || literals > output.len() - written {
            return Err("LZ4 literal bounds");
        }
        output[written..written + literals].copy_from_slice(&input[cursor..cursor + literals]);
        written += literals;
        cursor += literals;
        if cursor == input.len() {
            // Independent blocks finish with literals. The last five output
            // bytes are literals and the final match starts >=12 bytes before
            // the end, as required by the block format / liblz4 safe decoder.
            if written != output.len()
                || last_match.is_some_and(|start| literals < 5 || output.len() - start < 12)
            {
                return Err("LZ4 final sequence");
            }
            return Ok(());
        }
        if input.len() - cursor < 2 {
            return Err("truncated LZ4 offset");
        }
        let distance = u16::from_le_bytes([input[cursor], input[cursor + 1]]) as usize;
        cursor += 2;
        if distance == 0 || distance > written {
            return Err("LZ4 offset outside prior output");
        }
        let count = length(input, &mut cursor, (token & 15) as usize)?
            .checked_add(4)
            .ok_or("LZ4 match overflow")?;
        if count > output.len() - written {
            return Err("LZ4 match bounds");
        }
        last_match = Some(written);
        // Copy one available period, then double the initialized prefix. This
        // retains sequential overlapping-match semantics without a byte loop
        // for long repeated blocks, and never reads uninitialized output.
        let mut copied = count.min(distance);
        output.copy_within(written - distance..written - distance + copied, written);
        while copied < count {
            let chunk = copied.min(count - copied);
            output.copy_within(written..written + chunk, written + copied);
            copied += chunk;
        }
        written += count;
    }
    Err("missing final LZ4 literal sequence")
}

#[cfg(test)]
mod tests {
    use super::decode;

    #[test]
    fn literal_and_overlapping_match() {
        let mut literal = [0; 3];
        decode(b"\x30abc", &mut literal).unwrap();
        assert_eq!(&literal, b"abc");
        let mut matched = [0; 20];
        decode(b"\x1aaaa\x01\x00\x50bcdef", &mut matched).unwrap_err();
        decode(b"\x1aa\x01\x00\x50bcdef", &mut matched).unwrap();
        assert_eq!(&matched, b"aaaaaaaaaaaaaaabcdef");
    }

    #[test]
    fn reject_empty_truncated_offset_overrun_and_trailing() {
        for (encoded, size) in [
            (&b""[..], 3),
            (&b"\xf0"[..], 3),
            (&b"\x30ab"[..], 3),
            (&b"\x10a\x00\x00\x50bcdef"[..], 20),
            (&b"\x10a\x02\x00\x50bcdef"[..], 20),
            (&b"\x30abc\x00"[..], 3),
            (&b"\x30abc"[..], 2),
            (&b"\x1aa\x01\x00\x40bcde"[..], 19),
        ] {
            assert!(decode(encoded, &mut vec![0; size]).is_err());
        }
    }
}
