# sbti.how 拆解记录

快照时间：`2026-04-10`

本地快照来源：

- `data/snapshots/sbti_how_assets/app.js`
- `data/snapshots/sbti_how_assets/data.js`
- `data/sbti_how_snapshot.json`

## 题库结构

- 常规题：30 题
- 特殊题：2 题
- 维度数：15
- 每个维度固定 2 题
- 常规人格：25 个
- 特殊结果：2 个
  - `DRUNK`：隐藏人格
  - `HHHH`：兜底人格

维度顺序：

`S1 S2 S3 E1 E2 E3 A1 A2 A3 Ac1 Ac2 Ac3 So1 So2 So3`

## 计分规则

每个维度把两道题的 `value` 相加：

- `<= 3` 映射为 `L`
- `= 4` 映射为 `M`
- `>= 5` 映射为 `H`

把 15 维 `L/M/H` 映射成数值向量：

- `L = 1`
- `M = 2`
- `H = 3`

再和 25 个标准人格的 15 维模板做曼哈顿距离匹配：

- `distance = sum(abs(user[i] - type[i]))`
- `exact = 维度完全相同的个数`
- `similarity = round(max(0, (1 - distance / 30) * 100))`

排序优先级：

1. `distance` 越小越优先
2. `exact` 越大越优先
3. `similarity` 越大越优先

## 特殊分支

### `DRUNK`

满足以下条件时，直接覆盖常规人格结果：

- `drink_gate_q1 = 3`
- `drink_gate_q2 = 2`

### `HHHH`

如果最佳常规人格的 `similarity < 60`，则强制输出 `HHHH`。

## 本地文件对应关系

- 完整题库与人格库：`data/sbti_how_snapshot.json`
- 本地判分实现：`sbti_eval/scoring.py`
- OpenRouter 评测入口：`scripts/evaluate_openrouter_sbti.py`
