/** 仪式页录音：优先 MediaRecorder，回落 ScriptProcessor。输出 16kHz wav。 */

export function encodeWav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const write = (offset, text) => {
    for (let i = 0; i < text.length; i += 1) view.setUint8(offset + i, text.charCodeAt(i));
  };
  write(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  write(8, "WAVE");
  write(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  write(36, "data");
  view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i += 1) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

function downsample(chunks, fromRate, toRate) {
  const merged = new Float32Array(chunks.reduce((sum, item) => sum + item.length, 0));
  let pos = 0;
  for (const chunk of chunks) {
    merged.set(chunk, pos);
    pos += chunk.length;
  }
  if (fromRate === toRate) return merged;
  const ratio = fromRate / toRate;
  const length = Math.floor(merged.length / ratio);
  const out = new Float32Array(length);
  for (let i = 0; i < length; i += 1) {
    const start = Math.floor(i * ratio);
    const end = Math.min(merged.length, Math.floor((i + 1) * ratio));
    let acc = 0;
    for (let j = start; j < end; j += 1) acc += merged[j];
    out[i] = acc / Math.max(1, end - start);
  }
  return out;
}

async function decodeToWav16k(blob) {
  const ctx = new AudioContext();
  try {
    const raw = await blob.arrayBuffer();
    const audio = await ctx.decodeAudioData(raw.slice(0));
    const channel = audio.getChannelData(0);
    return encodeWav(downsample([channel], audio.sampleRate, 16000), 16000);
  } finally {
    await ctx.close();
  }
}

export async function startCapture() {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  });
  const startedAt = performance.now();
  let stopped = false;

  if (typeof MediaRecorder !== "undefined") {
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";
    const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    const chunks = [];
    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size) chunks.push(event.data);
    };
    recorder.start(200);
    return {
      startedAt,
      cancel() {
        stopped = true;
        try {
          if (recorder.state !== "inactive") recorder.stop();
        } catch (_) {
          /* ignore */
        }
        stream.getTracks().forEach((track) => track.stop());
      },
      async finish() {
        if (stopped) return null;
        const blob = await new Promise((resolve) => {
          recorder.onstop = () => {
            resolve(new Blob(chunks, { type: recorder.mimeType || "audio/webm" }));
          };
          recorder.stop();
        });
        stream.getTracks().forEach((track) => track.stop());
        if (performance.now() - startedAt < 450) {
          return { tooShort: true, blob: null };
        }
        try {
          return { tooShort: false, blob: await decodeToWav16k(blob) };
        } catch (_) {
          return { tooShort: false, blob: null, error: "录音转码失败" };
        }
      },
    };
  }

  const ctx = new AudioContext();
  const source = ctx.createMediaStreamSource(stream);
  const processor = ctx.createScriptProcessor(4096, 1, 1);
  const chunks = [];
  processor.onaudioprocess = (event) => {
    chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
  };
  const mute = ctx.createGain();
  mute.gain.value = 0;
  source.connect(processor);
  processor.connect(mute);
  mute.connect(ctx.destination);
  return {
    startedAt,
    cancel() {
      stopped = true;
      processor.disconnect();
      source.disconnect();
      stream.getTracks().forEach((track) => track.stop());
      ctx.close();
    },
    async finish() {
      processor.disconnect();
      source.disconnect();
      stream.getTracks().forEach((track) => track.stop());
      const rate = ctx.sampleRate;
      await ctx.close();
      if (stopped) return null;
      if (performance.now() - startedAt < 450) {
        return { tooShort: true, blob: null };
      }
      return {
        tooShort: false,
        blob: encodeWav(downsample(chunks, rate, 16000), 16000),
      };
    },
  };
}
