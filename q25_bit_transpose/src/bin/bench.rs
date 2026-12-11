
//! 指标打印：工作区大小、转置耗时与相对逐位搬运的倍数。

use q25_bit_transpose::BitMatrix;
use std::time::Instant;

fn build(n: usize, mut state: u64) -> BitMatrix {
    let mut words = Vec::with_capacity(n * (n / 64));
    for _ in 0..n * (n / 64) {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        words.push(state);
    }
    BitMatrix::from_words(n, &words).unwrap()
}

fn naive_words(m: &BitMatrix) -> Vec<u64> {
    let n = m.n();
    let w = n / 64;
    let src = m.words();
    let mut dst = vec![0u64; n * w];
    for r in 0..n {
        for c in 0..n {
            if (src[r * w + c / 64] >> (c % 64)) & 1 == 1 {
                dst[c * w + r / 64] |= 1u64 << (r % 64);
            }
        }
    }
    dst
}

fn main() {
    let n = 4096usize;
    let mut m = build(n, 0x9E37_79B9_7F4A_7C15);
    let mut scratch = vec![0u64; 512];

    let t0 = Instant::now();
    let ok = m.transpose_in_place(&mut scratch);
    let fast = t0.elapsed().as_secs_f64();

    let src = build(n, 0x9E37_79B9_7F4A_7C15);
    let t1 = Instant::now();
    let dst = naive_words(&src);
    let slow = t1.elapsed().as_secs_f64();

    let mut checksum = 0u64;
    for word in m.words() {
        checksum ^= *word;
    }
    let mut want = 0u64;
    for word in &dst {
        want ^= *word;
    }

    println!(
        "n={} ok={} scratch_words={} inplace_us={:.1} naive_us={:.1} speedup={:.1} checksum={} naive_checksum={}",
        n,
        ok,
        scratch.len(),
        fast * 1e6,
        slow * 1e6,
        slow / fast,
        checksum,
        want
    );
}
