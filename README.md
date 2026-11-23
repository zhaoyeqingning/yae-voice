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

仪式演示页（推荐展示）：启动后打开 http://127.0.0.1:8787/rite

```powershell
# 离线模板演示（陪伴 + 仪式都走假链路）
$env:YAE_WEB_FAKE="1"; python web_server.py

# 陪伴仍 fake，仪式改写/解读走真实 LLM（需 .env 密钥）
$env:YAE_WEB_FAKE="1"; $env:YAE_PLAY_LLM="1"; python web_server.py

# 全真实：直接 python web_server.py
```

页眉会显示「模板」或模型名。路径：知情声明 → **LLM 多轮口语问询**（至少两轮，接情绪再追问；无密钥时模板回落）→ 界面只显示焦点句、模型静默用改写 → 洗牌/展牌等待 → 自动逐张翻开与解读 → 收束 / 再问。  
规格见 [docs/占卜编排规格.md](docs/占卜编排规格.md)。闲聊壳仍在 `/`。指标在 `runs/play_turns.jsonl`。

推送到 GitHub 时，「提交检查」会把这次推送中的每一条提交单独检出并运行测试。
