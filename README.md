# Yae voice agent

仓库名 `yae-voice`。实时语音对话：一轮从转写开始，模型按字返回，切成小段后合成并播放。新的一轮会取消还在播放的旧回复。

第 1 步用假的转写、假的模型和假的播放器把这条链路跑通：第一小段在模型说完之前就开始合成，新的一轮会丢掉上一轮还没播出的音频，每一轮把听、想、说和合计时间追加到日志。还没有麦克风，也没有真实接口。

规范见 [docs/提交规范.md](docs/提交规范.md)。

```shell
python -m pip install -r requirements-dev.txt
python main.py
pytest -q
```

`python main.py` 会跑一轮假对话，在终端打印计时，并把同一条记录追加到 `runs/turns.jsonl`。这个目录不提交。

真实接口（OpenLux：`gemini-3.7-flash` 多模态 LLM + TTS）把密钥放进本地 `.env`（参考 `.env.example`），然后：

```shell
python live_smoke.py --text "用一句话介绍你自己"
```

LLM 默认 `LLM_MODEL=gemini-3.7-flash`，`LLM_ENABLE_THINKING=false`。可选 `--audio path.wav`（16kHz 单声道）把用户语音直送模型（不再走 ASR）；音频轮约定模型首行输出转写、空行后输出回复。

麦克风（按住空格录音，松开后直送模型）：

```shell
python scripts/bench_vad.py
python live_mic.py --turns 1
python live_mic.py --list-devices
```

文字正式入口（近黑陪伴界面：空状态、流式状态、停止、独立通话层）：

```shell
python web_server.py
```

浏览器打开 http://127.0.0.1:8787 。有 `.env` 密钥时走真实 LLM/TTS；否则或设 `YAE_WEB_FAKE=1` 用假链路。

玩法编排（阶段 A：文本占卜状态机，不经 ASR/TTS）：

```shell
python -m play
```

PowerShell 下开真实 LLM 解读：

```powershell
$env:YAE_PLAY_LLM="1"; python -m play
```

仪式演示页（推荐展示）：**无独立安装包**，源码安装后启动即可。

```powershell
cd voice-proto
python -m pip install -r requirements-dev.txt

# 离线模板演示（陪伴 + 仪式都走假链路）
$env:YAE_WEB_FAKE="1"; python web_server.py

# 陪伴仍 fake，仪式改写/解读走真实 LLM（需 .env 密钥）
$env:YAE_WEB_FAKE="1"; $env:YAE_PLAY_LLM="1"; python web_server.py

# 全真实：直接 python web_server.py
```

浏览器打开 http://127.0.0.1:8787/rite 。改后端解读 / 问询后需**重启** `web_server.py` 才会生效（前端静态带 `?v=` 可热刷）。

常用环境变量：`YAE_WEB_FAKE`、`YAE_PLAY_LLM`、`YAE_PLAY_TEMPLATE`、`YAE_PLAY_SEED`、`YAE_RITE_ASR_TEXT`（假链路注入转写）、`YAE_WEB_HOST` / `YAE_WEB_PORT`。

路径：知情声明 → **多轮口语问询**（至少两轮；可打字或点麦克风；无 ASR 密钥时请打字）→ 摊开自选 → 逐张解读（点「听完了」再收束）→ 再问 / 结束。顶栏可切塔罗 / 求签 / 梦境。演示复现可用 `?seed=7`。

**改编新主题**：见 [docs/占卜编排规格.md](docs/占卜编排规格.md)「主题扩展检查表」——改 `play/themes.py`，再补前端 chip / `LEAD` / `body[data-play]` 样式与测例。闲聊壳仍在 `/`。指标在 `runs/play_turns.jsonl`。

推送到 GitHub 时，「提交检查」会把这次推送中的每一条提交单独检出并运行测试。
