
//! 位矩阵原地转置入口（待实现）。
//!
//! 矩阵按行紧凑排布：n×n 个位，每行 n/64 个字，行内第 c 位落在第 c/64 个字的第 c%64 位上
//! （低位在前）。`n` 必须是 64 的正整数倍，其余尺寸一律视为非法请求。
//!
//! - `get` / `set`：越界返回 None，且不改变矩阵；
//! - `transpose_in_place`：原地转置方阵，只允许使用调用方给的这段工作区，
//!   工作区不足时返回 false 且矩阵保持不变。
//!
//! 非法请求只返回 None / false，不得影响后续调用。

/// 按行紧凑排布的 n×n 位矩阵。
pub struct BitMatrix {
    _n: usize,
}

impl BitMatrix {
    /// 新建 n×n 全零矩阵；n 不是 64 的正整数倍时返回 None。
    pub fn new(n: usize) -> Option<Self> {
        todo!("BitMatrix::new")
    }

    /// 用按行排布的字建矩阵；字数与 n 不符时返回 None。
    pub fn from_words(n: usize, words: &[u64]) -> Option<Self> {
        todo!("BitMatrix::from_words")
    }

    /// 阶数。
    pub fn n(&self) -> usize {
        todo!("BitMatrix::n")
    }

    /// 按行排布的全部字。
    pub fn words(&self) -> &[u64] {
        todo!("BitMatrix::words")
    }

    /// 读第 r 行第 c 位；越界返回 None。
    pub fn get(&self, r: usize, c: usize) -> Option<bool> {
        todo!("BitMatrix::get")
    }

    /// 写第 r 行第 c 位；越界返回 None 且不改动矩阵。
    pub fn set(&mut self, r: usize, c: usize, on: bool) -> Option<()> {
        todo!("BitMatrix::set")
    }

    /// 原地转置；工作区不足时返回 false 且矩阵不变。
    pub fn transpose_in_place(&mut self, scratch: &mut [u64]) -> bool {
        todo!("BitMatrix::transpose_in_place")
    }
}
