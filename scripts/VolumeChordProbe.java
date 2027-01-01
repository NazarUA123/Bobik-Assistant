import android.os.SystemClock;
import android.view.KeyEvent;
import android.view.InputEvent;

/** Shell-only integration probe. Sends real overlapping key events, no app hook. */
public class VolumeChordProbe {
    private static void send(java.lang.reflect.Method inject, Object input, long down, int action, int key) throws Exception {
        KeyEvent event = new KeyEvent(down, SystemClock.uptimeMillis(), action, key, 0);
        event.setSource(android.view.InputDevice.SOURCE_KEYBOARD);
        if (!Boolean.TRUE.equals(inject.invoke(input, event, 2))) throw new IllegalStateException("Key injection failed");
    }
    public static void main(String[] args) throws Exception {
        Class<?> manager = Class.forName("android.hardware.input.InputManager");
        Object input = manager.getMethod("getInstance").invoke(null);
        java.lang.reflect.Method inject = manager.getMethod("injectInputEvent", InputEvent.class, int.class);
        int first = args.length > 0 && args[0].equals("reverse") ? 25 : 24, second = first == 24 ? 25 : 24;
        long down = SystemClock.uptimeMillis();
        send(inject, input, down, KeyEvent.ACTION_DOWN, first);
        Thread.sleep(45);
        send(inject, input, down, KeyEvent.ACTION_DOWN, second);
        Thread.sleep(90);
        send(inject, input, down, KeyEvent.ACTION_UP, second);
        send(inject, input, down, KeyEvent.ACTION_UP, first);
        System.out.println("Volume chord sent " + first + "+" + second);
    }
}
