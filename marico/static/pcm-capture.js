// Normalise microphone input to 100 ms frames of 16 kHz, signed 16-bit PCM.
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.phase = 0;
    this.sum = 0;
    this.count = 0;
    this.frame = new DataView(new ArrayBuffer(3200));
    this.offset = 0;
  }

  process(inputs) {
    const input = inputs[0]?.[0];
    if (!input) return true;
    for (const value of input) {
      this.sum += value;
      this.count++;
      this.phase += 16000;
      if (this.phase >= sampleRate) {
        this.phase -= sampleRate;
        const sample = Math.max(-1, Math.min(1, this.sum / this.count));
        this.frame.setInt16(this.offset, sample < 0 ? sample * 32768 : sample * 32767, true);
        this.offset += 2;
        this.sum = 0;
        this.count = 0;
        if (this.offset === this.frame.byteLength) {
          this.port.postMessage(this.frame.buffer, [this.frame.buffer]);
          this.frame = new DataView(new ArrayBuffer(3200));
          this.offset = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("pcm-capture", PcmCapture);
