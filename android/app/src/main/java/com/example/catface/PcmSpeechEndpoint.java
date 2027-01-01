package com.example.catface;

/** Energy endpointing for an explicitly started 16 kHz PCM16 mono turn.
 * It never opens a microphone and is not a wake-word detector.
 */
final class PcmSpeechEndpoint {
    static final int CONTINUE = 0;
    static final int END_OF_SPEECH = 1;
    static final int NO_SPEECH = 2;
    static final int LIMIT = 3;
    private final int noSpeechSamples;
    private final int silenceSamples;
    private final int limitSamples;
    private int samples;
    private int voicedSamples;
    private int quietSamples;
    private boolean speech;
    private double noiseRms = 60.0;
    private float level;

    PcmSpeechEndpoint() { this(6000, 1000, 15000); }

    PcmSpeechEndpoint(int noSpeechMs, int silenceMs, int limitMs) {
        if (noSpeechMs <= 0 || silenceMs <= 0 || limitMs < noSpeechMs || limitMs > 60000)
            throw new IllegalArgumentException("Invalid speech timing");
        noSpeechSamples = noSpeechMs * 16;
        silenceSamples = silenceMs * 16;
        limitSamples = limitMs * 16;
    }

    /** Eight seconds to begin; allow a full question after that initial wait. */
    static PcmSpeechEndpoint followUp() { return new PcmSpeechEndpoint(8000, 650, 24000); }

    int accept(byte[] pcm, int count) {
        int frames = count / 2;
        if (frames == 0) return CONTINUE;
        double energy = 0;
        for (int i = 0; i + 1 < count; i += 2) {
            int value = (pcm[i] & 255) | (pcm[i + 1] << 8);
            energy += (double) value * value;
        }
        double rms = Math.sqrt(energy / frames);
        level = (float) Math.min(1.0, rms / 4800.0);
        samples += frames;
        double threshold = Math.max(speech ? 100.0 : 160.0, noiseRms * (speech ? 2.5 : 3.5));
        if (rms >= threshold) {
            voicedSamples += frames;
            quietSamples = 0;
            if (voicedSamples >= 1920) speech = true; // 120 ms; ignore brief clicks.
        } else if (speech) {
            quietSamples += frames;
        } else {
            voicedSamples = 0;
            noiseRms = noiseRms * .95 + Math.min(rms, 600.0) * .05;
        }
        if (speech && quietSamples >= silenceSamples) return END_OF_SPEECH;
        if (!speech && samples >= noSpeechSamples) return NO_SPEECH;
        return samples >= limitSamples ? LIMIT : CONTINUE;
    }

    float level() { return level; }
    boolean hasSpeech() { return speech; }
}
