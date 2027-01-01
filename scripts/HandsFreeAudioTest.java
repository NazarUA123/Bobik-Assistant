package com.example.catface;

import java.util.Arrays;

/** JVM checks for the production audio buffer, endpoint and wake confirmation. */
public final class HandsFreeAudioTest {
    private static int checks;
    private static void check(boolean value, String reason) {
        if (!value) throw new AssertionError(reason);
        checks++;
    }
    private static byte[] tone(int frames, int amplitude) {
        byte[] pcm = new byte[frames * 2];
        for (int i = 0; i < frames; i++) {
            short sample = (short) ((i % 2 == 0) ? amplitude : -amplitude);
            pcm[i * 2] = (byte) sample;
            pcm[i * 2 + 1] = (byte) (sample >> 8);
        }
        return pcm;
    }
    public static void main(String[] args) {
        HandsFreePcm history = new HandsFreePcm();
        byte[] stream = new byte[HandsFreePcm.WINDOW_BYTES * 3 + 640];
        for (int i = 0; i < stream.length; i++) stream[i] = (byte) (i * 31 + i / 251);
        for (int offset = 0; offset < stream.length; offset += 640) {
            history.append(Arrays.copyOfRange(stream, offset, offset + 640), 640);
            if (offset == HandsFreePcm.STEP_BYTES - 640) {
                check(history.snapshotDue(), "640 ms must make the first snapshot available");
                byte[] first = history.snapshot();
                check(Arrays.equals(Arrays.copyOfRange(first, first.length - HandsFreePcm.STEP_BYTES, first.length),
                    Arrays.copyOfRange(stream, 0, HandsFreePcm.STEP_BYTES)), "first snapshot must retain speech onset");
                check(Arrays.equals(Arrays.copyOf(first, first.length - HandsFreePcm.STEP_BYTES),
                    new byte[first.length - HandsFreePcm.STEP_BYTES]), "history before capture must be silent");
                check(!history.snapshotDue(), "submitted snapshot must not be sent again without new audio");
            }
        }
        check(Arrays.equals(history.snapshot(), Arrays.copyOfRange(stream, stream.length - HandsFreePcm.WINDOW_BYTES, stream.length)),
            "ring wrap must preserve exact PCM chronology");
        check(Arrays.equals(new HandsFreePcm().snapshot(), new byte[HandsFreePcm.WINDOW_BYTES]), "a new turn must never contain previous audio");
        boolean oddRejected = false;
        try { history.append(new byte[3], 3); } catch (IllegalArgumentException expected) { oddRejected = true; }
        check(oddRejected, "unaligned PCM must be rejected");

        check(HandsFreePcm.command("BOBIK, ¿qué hora es?").equals("qué hora es?"), "activation must be removed before chat");
        check(HandsFreePcm.command("¿Qué puede hacer BOBIK?").equals("¿Qué puede hacer BOBIK?"), "a name inside the question must not remove the question");
        check(HandsFreePcm.command("Bobi, dime hola").equals("dime hola"), "Whisper phonetic spelling must work");
        check(HandsFreePcm.command("BOBIK.").isEmpty(), "activation alone must never call the provider");
        check(HandsFreePcm.command("dime hola").equals("dime hola"), "Whisper need not repeat an activation already removed from audio");
        check(HandsFreePcm.command("microbobik dime hola").equals("microbobik dime hola"), "a substring must not remove command text");
        check(HandsFreePcm.command("  ").isEmpty(), "activation without subsequent recognized speech must never call chat");

        byte[] quiet = new byte[640];
        byte[] voice = tone(320, 1600);
        PcmSpeechEndpoint seeded = HandsFreePcm.commandEndpoint(tone(3200, 1600));
        check(seeded.hasSpeech(), "speech during the HTTP call must seed the command endpoint");
        PcmSpeechEndpoint silentHistory = HandsFreePcm.commandEndpoint(new byte[160000]);
        check(!silentHistory.hasSpeech() && silentHistory.accept(quiet, quiet.length) == PcmSpeechEndpoint.CONTINUE,
            "old silence after wake must not consume the time to begin a question");
        PcmSpeechEndpoint endpoint = new PcmSpeechEndpoint();
        for (int i = 0; i < 5; i++) check(endpoint.accept(voice, voice.length) == PcmSpeechEndpoint.CONTINUE, "short sound should continue");
        check(!endpoint.hasSpeech(), "a click shorter than 120 ms must not establish speech");
        endpoint.accept(quiet, quiet.length);
        for (int i = 0; i < 10; i++) endpoint.accept(voice, voice.length);
        check(endpoint.hasSpeech(), "real voice should establish speech");
        int result = PcmSpeechEndpoint.CONTINUE;
        for (int i = 0; i < 50; i++) result = endpoint.accept(quiet, quiet.length);
        check(result == PcmSpeechEndpoint.END_OF_SPEECH, "one second of silence must finish the command");
        endpoint = new PcmSpeechEndpoint();
        for (int i = 0; i < 300; i++) result = endpoint.accept(quiet, quiet.length);
        check(result == PcmSpeechEndpoint.NO_SPEECH, "an empty manual capture must be bounded");
        endpoint = new PcmSpeechEndpoint();
        for (int i = 0; i < 750; i++) result = endpoint.accept(voice, voice.length);
        check(result == PcmSpeechEndpoint.LIMIT, "continuous sound must stop at 15 seconds");

        endpoint = PcmSpeechEndpoint.followUp();
        for (int i = 0; i < 399; i++) result = endpoint.accept(quiet, quiet.length);
        check(result == PcmSpeechEndpoint.CONTINUE, "live must leave the full eight seconds to begin speaking");
        check(endpoint.accept(quiet, quiet.length) == PcmSpeechEndpoint.NO_SPEECH,
            "an empty live window must end at eight seconds without inventing speech");
        check(!endpoint.hasSpeech(), "silence in a live window must never be sent to STT");

        endpoint = PcmSpeechEndpoint.followUp();
        for (int i = 0; i < 399; i++) endpoint.accept(quiet, quiet.length);
        for (int i = 0; i < 6; i++) result = endpoint.accept(voice, voice.length);
        check(result == PcmSpeechEndpoint.CONTINUE && endpoint.hasSpeech(),
            "speech beginning just before the live timeout must still establish a turn");
        for (int i = 0; i < 32; i++) result = endpoint.accept(quiet, quiet.length);
        check(result == PcmSpeechEndpoint.CONTINUE, "640 ms of live silence must leave the word boundary open");
        byte[] tenMs = new byte[320];
        check(endpoint.accept(tenMs, tenMs.length) == PcmSpeechEndpoint.END_OF_SPEECH,
            "650 ms of live silence must finish the utterance");

        endpoint = PcmSpeechEndpoint.followUp();
        for (int i = 0; i < 1200; i++) result = endpoint.accept(voice, voice.length);
        check(result == PcmSpeechEndpoint.LIMIT, "continuous live speech must also have a hard duration bound");
        check(!PcmSpeechEndpoint.followUp().hasSpeech(), "a reopened live window must not inherit voice from its predecessor");
        System.out.println("Hands-free audio: " + checks + " checks passed");
    }
}
