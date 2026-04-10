# llm-sbti 🧠

一个把 [`sbti.how`](https://sbti.how/) 的题库与判定逻辑固化到本地、再对各类大模型做人格评测与静态展示的小项目。

现在这个仓库已经包含三部分能力：

- 🧩 本地题库与判分逻辑
- 🤖 面向 OpenRouter / OpenAI-compatible 平台的批量评测脚本
- 🌐 GitHub Pages 静态展示站，展示模型结果、输入 prompt、选项与原始输出

## 功能概览 ✨

- 抽取并保存 `sbti.how` 的题库、人格库、维度解释与判定逻辑
- 本地计算 15 维人格向量、最佳匹配人格、特殊分支人格
- 支持从 `data/models.json` + `data/platforms.json` 读取模型与平台配置
- 支持通过 `.env` 管理 API Key
- 支持把评测结果 JSONL 转换为前端站点使用的 `web/model_result.json`
- 支持通过 GitHub Actions 自动部署到 GitHub Pages

## 目录结构 📁

- `data/`
  `sbti.how` 本地快照、模型配置、平台配置、题库与人格库导出
- `sbti_eval/`
  本地判分、答案解析、请求封装
- `scripts/evaluate_openrouter_sbti.py`
  批量评测入口
- `scripts/build_model_result_json.py`
  将单个评测结果 JSONL 转为前端可读取的站点数据
- `web/`
  GitHub Pages 静态站点目录
- `tests/`
  单元测试
- `docs/sbti-how-analysis.md`
  对原站判定逻辑的拆解说明

## 环境要求 ⚙️

- Python `>= 3.10`
- 一个可用的 `.env` 文件

先基于示例创建本地环境变量文件：

```bash
cp .env.example .env
```

当前会读取这些环境变量：

- `OPENROUTER_API_KEY`
- `AIHUBMIX_API_KEY`
- `INTERN_AI_API_KEY`

## 模型评测 🚀

先做 dry-run，看看将要评测哪些模型：

```bash
python3 scripts/evaluate_openrouter_sbti.py \
  --dry-run \
  -m data/models.json \
  --platforms data/platforms.json
```

实际运行模型评测：

```bash
python3 scripts/evaluate_openrouter_sbti.py \
  -m data/models.json \
  --platforms data/platforms.json \
  --concurrency 2 \
  --output results/openrouter-sbti-targeted-v5.jsonl
```

只跑指定模型：

```bash
python3 scripts/evaluate_openrouter_sbti.py \
  -m data/models.json \
  --platforms data/platforms.json \
  --model-id gpt-5.4 \
  --model-id gemini-3.1-pro-preview
```

## 结果转站点数据 🔄

当前前端展示只使用一个结果文件进行转换：

- `results/eval-jsonmd-20260410.jsonl`

把它转换成前端所需的 JSON：

```bash
python3 scripts/build_model_result_json.py \
  --snapshot data/sbti_how_snapshot.json \
  --input results/eval-jsonmd-20260410.jsonl \
  --output web/model_result.json
```

转换后，前端只会读取：

- `web/model_result.json`

说明：

- `results/` 是本地实验目录，不参与版本管理
- 发布到 GitHub Pages 的内容是 `web/` 目录
- 如果评测结果更新，需要重新运行一次上面的转换命令

## 本地预览站点 🖥️

在仓库根目录启动一个静态文件服务：

```bash
python3 -m http.server 8000
```

然后访问：

```text
http://localhost:8000/web/
```

站点中会展示：

- 模型总览页
- 单个模型的详情页
- 输入 prompt 的独立 block
- 最终人格结果、Top 3 匹配、题目选项回放
- 模型原始输出与提取出的最终 JSON

## GitHub Pages 部署 🌍

项目已经提供 Pages workflow：

- `.github/workflows/deploy-pages.yml`

发布方式：

- 使用 GitHub Actions
- 上传目录为 `web/`

如果你已经在仓库设置中启用 GitHub Pages 并选择 Actions 作为来源，推送到默认分支后就会自动部署。

## 本地判分规则 🧮

- 共 15 个维度
- 每个维度由 2 道题组成
- 两题分数求和后映射为：
  - `<= 3 => L`
  - `= 4 => M`
  - `>= 5 => H`
- 25 个常规人格按 15 维模板做距离匹配
- 若 `drink_gate_q1 = 3` 且 `drink_gate_q2 = 2`，直接输出 `DRUNK`
- 若最佳常规人格匹配度 `< 60`，输出 `HHHH`

更多细节见：

- `docs/sbti-how-analysis.md`

## 测试 ✅

运行全部测试：

```bash
python3 -m unittest discover -s tests -v
```

## 致谢 🙏

- 原始题库、结果页灵感与规则来源：[`sbti.how`](https://sbti.how/)
- 开源仓库地址：[`Spico197/llm-sbti`](https://github.com/Spico197/llm-sbti)

## License 📄

本仓库使用 `LICENSE` 中定义的许可协议。
