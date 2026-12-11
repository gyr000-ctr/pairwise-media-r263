
//! 位矩阵原地转置。
//!
//! 矩阵按行紧凑排布：n×n 个位，每行 n/64 个字，行内第 c 位落在第 c/64 个字的第 c%64 位上
//! （低位在前）。`n` 必须是 64 的正整数倍，其余尺寸一律视为非法请求。
//!
//! - `get` / `set`：越界返回 None，且不改变矩阵；
//! - `transpose_in_place`：原地转置方阵，只允许使用调用方给的这段工作区，
//!   工作区不足时返回 false 且矩阵保持不变。
//!
//! 非法请求只返回 None / false，不得影响后续调用。
//!
//! 实现要点：转置按 64×64 位块进行。对角块读入工作区、用 6 轮掩码交换完成
//! 块内转置后写回；非对角块 (bi,bj) 与 (bj,bi) 成对读入工作区，各自转置后
//! 交叉写回，从而除调用方给的工作区外不需要任何额外存储。

/// 按行紧凑排布的 n×n 位矩阵。
pub struct BitMatrix {
    n: usize,
    words: Vec<u64>,
}

impl BitMatrix {
    /// 校验阶数并计算总字数；非法阶数或溢出返回 None。
    fn total_words(n: usize) -> Option<usize> {
        if n == 0 || !n.is_multiple_of(64) {
            return None;
        }
        (n / 64).checked_mul(n)
    }

    /// 新建 n×n 全零矩阵；n 不是 64 的正整数倍时返回 None。
    pub fn new(n: usize) -> Option<Self> {
        let total = Self::total_words(n)?;
        let mut words: Vec<u64> = Vec::new();
        // 分配失败（阶数过大）同样视为非法请求，不让进程退出。
        if words.try_reserve_exact(total).is_err() {
            return None;
        }
        words.resize(total, 0);
        Some(BitMatrix { n, words })
    }

    /// 用按行排布的字建矩阵；字数与 n 不符时返回 None。
    pub fn from_words(n: usize, words: &[u64]) -> Option<Self> {
        let total = Self::total_words(n)?;
        if words.len() != total {
            return None;
        }
        Some(BitMatrix {
            n,
            words: words.to_vec(),
        })
    }

    /// 阶数。
    pub fn n(&self) -> usize {
        self.n
    }

    /// 按行排布的全部字。
    pub fn words(&self) -> &[u64] {
        &self.words
    }

    /// 读第 r 行第 c 位；越界返回 None。
    pub fn get(&self, r: usize, c: usize) -> Option<bool> {
        if r >= self.n || c >= self.n {
            return None;
        }
        let w = self.n / 64;
        Some((self.words[r * w + c / 64] >> (c % 64)) & 1 == 1)
    }

    /// 写第 r 行第 c 位；越界返回 None 且不改动矩阵。
    pub fn set(&mut self, r: usize, c: usize, on: bool) -> Option<()> {
        if r >= self.n || c >= self.n {
            return None;
        }
        let w = self.n / 64;
        let idx = r * w + c / 64;
        let bit = 1u64 << (c % 64);
        if on {
            self.words[idx] |= bit;
        } else {
            self.words[idx] &= !bit;
        }
        Some(())
    }

    /// 原地转置；工作区不足时返回 false 且矩阵不变。
    ///
    /// 至少需要 128 字的工作区（n == 64 时 64 字）；工作区更大时一次
    /// 处理更多块对，减少矩阵上的往返趟数。
    pub fn transpose_in_place(&mut self, scratch: &mut [u64]) -> bool {
        let n = self.n;
        let w = n / 64;
        let need = if w == 1 { 64 } else { 128 };
        if scratch.len() < need {
            return false;
        }
        let words = self.words.as_mut_slice();

        // 每个块对需要两块 64 字的缓冲；工作区够大时一批处理多个块对。
        let pairs_per_pass = (scratch.len() / 128).max(1);
        let buf = &mut scratch[..pairs_per_pass * 128];

        for bi in 0..w {
            // 对角块：读入、块内转置、写回。
            let dbase = 64 * bi * w + bi;
            for i in 0..64 {
                buf[i] = words[dbase + i * w];
            }
            transpose64(&mut buf[..64]);
            for i in 0..64 {
                words[dbase + i * w] = buf[i];
            }

            // 非对角块对 (bi,bj) <-> (bj,bi)，按批处理。
            let mut bj = bi + 1;
            while bj < w {
                let batch = pairs_per_pass.min(w - bj);
                // 批量读入。
                for p in 0..batch {
                    let bjj = bj + p;
                    let abase = 64 * bi * w + bjj;
                    let bbase = 64 * bjj * w + bi;
                    let slot = &mut buf[p * 128..p * 128 + 128];
                    for i in 0..64 {
                        slot[i] = words[abase + i * w];
                        slot[64 + i] = words[bbase + i * w];
                    }
                }
                // 块内转置（工作区内连续，缓存友好）。
                for p in 0..batch {
                    let slot = &mut buf[p * 128..p * 128 + 128];
                    transpose64(&mut slot[..64]);
                    transpose64(&mut slot[64..128]);
                }
                // 交叉写回：A 的转置写到 B 的位置，反之亦然。
                for p in 0..batch {
                    let bjj = bj + p;
                    let abase = 64 * bi * w + bjj;
                    let bbase = 64 * bjj * w + bi;
                    let slot = &buf[p * 128..p * 128 + 128];
                    for i in 0..64 {
                        words[bbase + i * w] = slot[i];
                        words[abase + i * w] = slot[64 + i];
                    }
                }
                bj += batch;
            }
        }
        true
    }
}

/// 64×64 位块原地转置：`a` 的前 64 个字视为 64 行，转置后第 i 字的第 j 位
/// 等于原来第 j 字的第 i 位。6 轮掩码交换，每轮 32 次三字操作。
#[inline]
fn transpose64(a: &mut [u64]) {
    debug_assert!(a.len() >= 64);
    let mut j = 32usize;
    let mut m = 0x0000_0000_FFFF_FFFFu64;
    while j != 0 {
        let mut k = 0usize;
        while k < 64 {
            for kk in k..k + j {
                let t = ((a[kk] >> j) ^ a[kk + j]) & m;
                a[kk] ^= t << j;
                a[kk + j] ^= t;
            }
            k += 2 * j;
        }
        j >>= 1;
        m ^= m << j;
    }
}
