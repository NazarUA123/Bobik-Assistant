package com.example.catface;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;

/** Bounded, request-local reference cancellation for the assistant's own PCM speech.
 * Android AEC remains the primary acoustic canceller. This independently rejects
 * a delayed/scaled copy of the known response instead of trusting its wake word.
 */
final class PlaybackEchoFilter {
    private final short[] reference;
    private volatile long startedAt = Long.MIN_VALUE;
    volatile float lastCorrelation;
    private static final int RATE = 16000;
    private static final int MAX_SECONDS = 240;

    PlaybackEchoFilter(short[] reference) { this.reference = reference.clone(); }

    static PlaybackEchoFilter fromWav(File file) throws IOException {
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            if (input.length() > 16000000 || input.readInt() != 0x52494646) throw new IOException("Invalid WAV");
            input.skipBytes(4);
            if (input.readInt() != 0x57415645) throw new IOException("Invalid WAV");
            int channels = 0, rate = 0, bits = 0, format = 0;
            long start = 0, bytes = 0;
            while (input.getFilePointer() + 8 <= input.length()) {
                int chunk = input.readInt();
                long length = Integer.reverseBytes(input.readInt()) & 0xffffffffL;
                long next = input.getFilePointer() + length + (length & 1);
                if (next > input.length() || length > 16000000) throw new IOException("Invalid WAV chunk");
                if (chunk == 0x666d7420 && length >= 16) {
                    format = Short.reverseBytes(input.readShort()) & 0xffff;
                    channels = Short.reverseBytes(input.readShort()) & 0xffff;
                    rate = Integer.reverseBytes(input.readInt());
                    input.skipBytes(6);
                    bits = Short.reverseBytes(input.readShort()) & 0xffff;
                } else if (chunk == 0x64617461) { start = input.getFilePointer(); bytes = length; }
                input.seek(next);
            }
            if (format != 1 || bits != 16 || channels < 1 || channels > 2 || rate < 8000 || rate > 48000 || start == 0)
                throw new IOException("Unsupported PCM WAV");
            int frames = (int) (bytes / (channels * 2));
            if (frames < 1 || frames > (long) rate * MAX_SECONDS) throw new IOException("Unsupported WAV duration");
            short[] result = new short[(int) ((long) frames * RATE / rate)];
            input.seek(start);
            int index = 0;
            double left = frame(input, channels), right = frames > 1 ? frame(input, channels) : left;
            for (int i = 0; i < result.length; i++) {
                double position = (double) i * rate / RATE;
                int target = (int) position;
                while (index < target) {
                    left = right;
                    index++;
                    right = index + 1 < frames ? frame(input, channels) : left;
                }
                result[i] = (short) Math.round(left + (right - left) * (position - target));
            }
            return new PlaybackEchoFilter(result);
        }
    }

    private static double frame(RandomAccessFile input, int channels) throws IOException {
        int value = Short.reverseBytes(input.readShort());
        if (channels == 2) value = (value + Short.reverseBytes(input.readShort())) / 2;
        return value;
    }

    void start(long elapsedMillis) { startedAt = elapsedMillis; }

    byte[] clean(byte[] microphone, long endMillis) {
        byte[] result = microphone.clone();
        if (startedAt == Long.MIN_VALUE || microphone.length < 320 || microphone.length > 256000 || (microphone.length & 1) != 0)
            return result;
        int frames = microphone.length / 2;
        int expected = (int) Math.max(Integer.MIN_VALUE / 2, Math.min(Integer.MAX_VALUE / 2,
                (endMillis - startedAt) * 16L - frames));
        // The microphone/renderer clocks differ by their device buffers and the
        // acoustic path. Search only one second around the measured position.
        int best = expected;
        double score = 0;
        for (int shift = expected - 14400; shift <= expected + 3200; shift += 64) {
            double candidate = correlation(microphone, shift, 8);
            if (candidate > score) { score = candidate; best = shift; }
        }
        int coarse = best;
        for (int shift = coarse - 64; shift <= coarse + 64; shift += 2) {
            double candidate = correlation(microphone, shift, 8);
            if (candidate > score) { score = candidate; best = shift; }
        }
        coarse = best;
        for (int shift = coarse - 2; shift <= coarse + 2; shift++) {
            double candidate = correlation(microphone, shift, 4);
            if (candidate > score) { score = candidate; best = shift; }
        }
        lastCorrelation = (float) score;
        // Unrelated near-end speech must pass through unaltered. The full
        // window, not the wake-word score, determines this reference match.
        if (score < .20) return result;
        double dot = 0, referenceEnergy = 0, inputEnergy = 0;
        for (int i = 0; i < frames; i++) {
            double x = sample(microphone, i), r = reference(best + i);
            dot += x * r;
            referenceEnergy += r * r;
            inputEnergy += x * x;
        }
        if (referenceEnergy < 1 || inputEnergy < 1) return result;
        double gain = Math.max(0, Math.min(8, dot / referenceEnergy));
        if (gain < .002) return result;
        double residualEnergy = 0;
        for (int i = 0; i < frames; i++) {
            int residual = (int) Math.round(sample(microphone, i) - gain * reference(best + i));
            residual = Math.max(Short.MIN_VALUE, Math.min(Short.MAX_VALUE, residual));
            residualEnergy += (double) residual * residual;
            result[i * 2] = (byte) residual;
            result[i * 2 + 1] = (byte) (residual >> 8);
        }
        // A virtually exact copy is the device itself, even if Piper says
        // BOBIK. Do not amplify/normalize its tiny numerical residual.
        if (score > .97 && residualEnergy < inputEnergy * .02) return new byte[result.length];
        return result;
    }

    private double correlation(byte[] microphone, int shift, int stride) {
        double dot = 0, a = 0, b = 0;
        int useful = 0;
        for (int i = 0; i < microphone.length / 2; i += stride) {
            double x = sample(microphone, i), r = reference(shift + i);
            dot += x * r; a += x * x; b += r * r;
            if (r != 0) useful++;
        }
        return useful < 80 || a < 1 || b < 1 ? 0 : Math.max(0, dot / Math.sqrt(a * b));
    }

    private static short sample(byte[] pcm, int frame) {
        return (short) ((pcm[frame * 2] & 255) | (pcm[frame * 2 + 1] << 8));
    }

    private short reference(int frame) { return frame < 0 || frame >= reference.length ? 0 : reference[frame]; }
}
