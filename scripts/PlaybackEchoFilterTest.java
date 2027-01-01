package com.example.catface;

import java.io.DataOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.util.Arrays;
import java.util.Random;

/** Deterministic noise fixtures test reference cancellation without recorded speech. */
public final class PlaybackEchoFilterTest {
    private static int checks;
    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
        checks++;
    }
    private static short[] noise(int count, int seed, int level) {
        Random random = new Random(seed);
        short[] result = new short[count];
        for (int i=0;i<count;i++) result[i]=(short)(random.nextInt(level*2+1)-level);
        return result;
    }
    private static byte[] pcm(short[] values) {
        byte[] result=new byte[values.length*2];
        for(int i=0;i<values.length;i++) {result[2*i]=(byte)values[i];result[2*i+1]=(byte)(values[i]>>8);}
        return result;
    }
    private static int sample(byte[] values,int at) {return (short)((values[at*2]&255)|(values[at*2+1]<<8));}
    private static double energy(byte[] values) {
        double result=0;for(int i=0;i<values.length/2;i++){double x=sample(values,i);result+=x*x;}return result;
    }
    public static void main(String[] args) throws Exception {
        short[] reference=noise(64000,17,12000);
        short[] window=Arrays.copyOfRange(reference,16000,32000);
        for(int i=0;i<window.length;i++) window[i]=(short)(window[i]*.6);
        byte[] echo=pcm(window);
        PlaybackEchoFilter filter=new PlaybackEchoFilter(reference);
        check(Arrays.equals(filter.clean(echo,3000),echo),"Unstarted filter must not alter microphone PCM");
        filter.start(1000);
        byte[] cleaned=filter.clean(echo,3000);
        check(energy(cleaned)<energy(echo)*.001,"Known delayed scaled playback must be rejected");
        check(filter.lastCorrelation>.99f,"Exact playback must match its reference");
        byte[] unrelated=pcm(noise(16000,91,7000));
        check(Arrays.equals(filter.clean(unrelated,3000),unrelated),"Unrelated nearby speech must pass unchanged");
        short[] near=noise(16000,62,5000),mixed=window.clone();
        for(int i=0;i<mixed.length;i++) mixed[i]=(short)(mixed[i]+near[i]);
        byte[] residual=filter.clean(pcm(mixed),3000);
        double error=0;
        for(int i=0;i<near.length;i++){double x=sample(residual,i)-near[i];error+=x*x;}
        check(error<energy(pcm(near))*.02,"Echo removal must preserve independent nearby speech");
        check(Arrays.equals(filter.clean(new byte[256002],3000),new byte[256002]),"Oversize windows must remain bounded");

        File wav=File.createTempFile("bobik-echo-fixture-", ".wav");
        try {
            try(DataOutputStream out=new DataOutputStream(new FileOutputStream(wav))) {
                out.writeBytes("RIFF");out.writeInt(Integer.reverseBytes(36+reference.length*2));out.writeBytes("WAVEfmt ");
                out.writeInt(Integer.reverseBytes(16));out.writeShort(Short.reverseBytes((short)1));out.writeShort(Short.reverseBytes((short)1));
                out.writeInt(Integer.reverseBytes(16000));out.writeInt(Integer.reverseBytes(32000));
                out.writeShort(Short.reverseBytes((short)2));out.writeShort(Short.reverseBytes((short)16));
                out.writeBytes("data");out.writeInt(Integer.reverseBytes(reference.length*2));out.write(pcm(reference));
            }
            PlaybackEchoFilter decoded=PlaybackEchoFilter.fromWav(wav);decoded.start(1000);
            check(energy(decoded.clean(echo,3000))<energy(echo)*.001,"WAV reference must cancel the same PCM");
            try(FileOutputStream out=new FileOutputStream(wav)){out.write(new byte[]{1,2,3,4});}
            boolean rejected=false;try{PlaybackEchoFilter.fromWav(wav);}catch(java.io.IOException expected){rejected=true;}
            check(rejected,"Malformed WAV must be rejected");
        } finally {if(!wav.delete())wav.deleteOnExit();}
        System.out.println("Playback echo: "+checks+" checks passed");
    }
}
