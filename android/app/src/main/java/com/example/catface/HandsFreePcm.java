package com.example.catface;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Bounded PCM history and command cleanup after confirmed model activation. */
final class HandsFreePcm {
    static final int WINDOW_BYTES = 102400; // 3.2 seconds, mono PCM16 / 16 kHz.
    static final int STEP_BYTES = 20480; // 640 ms.
    private final byte[] ring = new byte[WINDOW_BYTES];
    private int cursor;
    private int collected;
    private int sinceSnapshot;
    // Whisper sometimes spells the name phonetically; a name is still required.
    private static final Pattern WAKE = Pattern.compile("(?iu)^[\\s,.!?:;¿¡-]*b[oó]b(?:ik|ic|i|by|y)\\b[\\s,.!?:;¿¡-]*");

    void append(byte[] pcm, int count) {
        if (count < 0 || count > pcm.length || count % 2 != 0) throw new IllegalArgumentException("PCM16");
        for (int i = 0; i < count; i++) {
            ring[cursor] = pcm[i];
            cursor = (cursor + 1) % ring.length;
        }
        collected = Math.min(ring.length, collected + count);
        sinceSnapshot += count;
    }

    boolean snapshotDue() { return collected >= 12800 && sinceSnapshot >= STEP_BYTES; }

    byte[] snapshot() {
        byte[] result = new byte[ring.length];
        // Unfilled history stays silent; no previous turn can be replayed.
        int first = (cursor - collected + ring.length) % ring.length;
        int target = ring.length - collected;
        for (int i = 0; i < collected; i++) result[target + i] = ring[(first + i) % ring.length];
        sinceSnapshot = 0;
        return result;
    }

    static String command(String transcript) {
        Matcher match = WAKE.matcher(transcript);
        if (!match.find()) return transcript.trim();
        return transcript.substring(match.end()).trim();
    }

    static PcmSpeechEndpoint commandEndpoint(byte[] afterWake) {
        PcmSpeechEndpoint candidate = new PcmSpeechEndpoint();
        // Seed only with audio AFTER the activation, so the wake word cannot
        // finish a question before the user has begun it.
        for (int offset = 0; offset < afterWake.length; offset += 640) {
            int count = Math.min(640, afterWake.length - offset);
            byte[] block = new byte[count];
            System.arraycopy(afterWake, offset, block, 0, count);
            candidate.accept(block, count);
        }
        // Old silence must not consume the user's time to start a question.
        return candidate.hasSpeech() ? candidate : new PcmSpeechEndpoint();
    }
}
