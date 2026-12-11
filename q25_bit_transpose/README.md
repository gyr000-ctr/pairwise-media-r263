# q25_bit_transpose

## 现象与目标

位图服务的下游按列消费，需要把按行存储的位矩阵转置成按列；现在逐位搬运一层，规模一上去耗时随位数线性上涨，另开一份等大副本又让常驻翻倍。请交付可被 Rust 宿主链接的组件：转置后的每个字逐项给出，任一与只读参照不一致即不合格，越界请求与尺寸不合的请求必须被拒绝且不影响后续。四千阶方阵下转置比逐位搬运快 20 倍以上，额外工作区不超过 4 KB。不引入第三方 crate，仅使用标准库。

## 怎么跑

```bash
cd q25_bit_transpose && cargo test --release --offline -q
cd q25_bit_transpose && cargo run --release --offline --bin bench
```

- 所属领域：AI Infra 与底层算法
- 子方向：C/C++/Rust 极限性能优化
- 任务类型：功能开发
- 环境可复现等级：无外部依赖（离线）
